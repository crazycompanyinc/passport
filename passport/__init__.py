"""Passport - Agent Identity & Reputation"""
__version__ = "1.0.0"

from dataclasses import dataclass, field
from typing import Optional
import json, time, sqlite3, os, hashlib
from pathlib import Path

DB_PATH = Path.home() / ".passport" / "passport.db"

@dataclass
class AgentIdentity:
    agent_id: str = ""
    name: str = ""
    public_key: str = ""
    created_at: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

    @property
    def did(self):
        return f"did:agent:{hashlib.sha256(self.agent_id.encode()).hexdigest()[:16]}"

@dataclass
class Credential:
    id: str = ""
    agent_id: str = ""
    cred_type: str = ""  # api_key, certificate, capability
    value: str = ""
    issued_at: float = field(default_factory=time.time)
    expires_at: float = 0
    revoked: bool = False

@dataclass
class ReputationEntry:
    agent_id: str = ""
    platform: str = ""
    rating: float = 0.0
    total_reviews: int = 0
    achievements: list = field(default_factory=list)
    updated_at: float = field(default_factory=time.time)


class PassportDB:
    def __init__(self, path=None):
        self.path = str(path or DB_PATH)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.init()

    def init(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS identities (agent_id TEXT PRIMARY KEY, name TEXT, public_key TEXT, created_at REAL, metadata TEXT);
            CREATE TABLE IF NOT EXISTS credentials (id TEXT PRIMARY KEY, agent_id TEXT, cred_type TEXT, value TEXT, issued_at REAL, expires_at REAL, revoked INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS reputation (agent_id TEXT, platform TEXT, rating REAL, total_reviews INTEGER, achievements TEXT, updated_at REAL, PRIMARY KEY(agent_id, platform));
            CREATE TABLE IF NOT EXISTS delegations (id TEXT PRIMARY KEY, from_agent TEXT, to_agent TEXT, scope TEXT, issued_at REAL, expires_at REAL, revoked INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS history (id TEXT PRIMARY KEY, agent_id TEXT, action TEXT, details TEXT, timestamp REAL);
        """)
        self.conn.commit()

    def register(self, identity):
        self.conn.execute("INSERT OR REPLACE INTO identities VALUES (?,?,?,?,?)",
            (identity.agent_id, identity.name, identity.public_key, identity.created_at,
             json.dumps(identity.metadata)))
        self.conn.commit()
        return identity.did

    def get_identity(self, agent_id):
        row = self.conn.execute("SELECT * FROM identities WHERE agent_id=?", (agent_id,)).fetchone()
        return dict(row) if row else None

    def issue_credential(self, agent_id, cred_type, value, expires_at=0):
        cred = Credential(id=f"cred_{int(time.time()*1000)}", agent_id=agent_id,
                         cred_type=cred_type, value=value, expires_at=expires_at)
        self.conn.execute("INSERT INTO credentials VALUES (?,?,?,?,?,?,?)",
            (cred.id, cred.agent_id, cred.cred_type, cred.value, cred.issued_at, cred.expires_at, 0))
        self.conn.commit()
        return cred.id

    def revoke_credential(self, cred_id):
        self.conn.execute("UPDATE credentials SET revoked=1 WHERE id=?", (cred_id,))
        self.conn.commit()

    def verify_credential(self, cred_id):
        row = self.conn.execute("SELECT * FROM credentials WHERE id=?", (cred_id,)).fetchone()
        if not row:
            return False
        if row['revoked']:
            return False
        if row['expires_at'] > 0 and row['expires_at'] < time.time():
            return False
        return True

    def update_reputation(self, agent_id, platform, rating, achievements=None):
        existing = self.conn.execute("SELECT * FROM reputation WHERE agent_id=? AND platform=?",
                                     (agent_id, platform)).fetchone()
        if existing:
            new_total = existing['total_reviews'] + 1
            new_rating = (existing['rating'] * existing['total_reviews'] + rating) / new_total
            all_achievements = json.loads(existing['achievements'] or '[]')
            if achievements:
                all_achievements.extend(achievements)
            self.conn.execute("UPDATE reputation SET rating=?, total_reviews=?, achievements=?, updated_at=? WHERE agent_id=? AND platform=?",
                (round(new_rating, 2), new_total, json.dumps(all_achievements), time.time(), agent_id, platform))
        else:
            self.conn.execute("INSERT INTO reputation VALUES (?,?,?,?,?,?)",
                (agent_id, platform, rating, 1, json.dumps(achievements or []), time.time()))
        self.conn.commit()

    def get_reputation(self, agent_id):
        rows = self.conn.execute("SELECT * FROM reputation WHERE agent_id=?", (agent_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_overall_rating(self, agent_id):
        reps = self.get_reputation(agent_id)
        if not reps:
            return 0.0
        total_weight = sum(r['total_reviews'] for r in reps)
        if total_weight == 0:
            return 0.0
        return round(sum(r['rating'] * r['total_reviews'] for r in reps) / total_weight, 2)

    def delegate(self, from_agent, to_agent, scope, expires_at=0):
        d_id = f"del_{int(time.time()*1000)}"
        self.conn.execute("INSERT INTO delegations VALUES (?,?,?,?,?,?,?)",
            (d_id, from_agent, to_agent, scope, time.time(), expires_at, 0))
        self.conn.commit()
        return d_id

    def get_delegations(self, agent_id):
        rows = self.conn.execute("SELECT * FROM delegations WHERE from_agent=? AND revoked=0", (agent_id,)).fetchall()
        return [dict(r) for r in rows]

    def add_history(self, agent_id, action, details=""):
        h_id = f"hist_{int(time.time()*1000)}"
        self.conn.execute("INSERT INTO history VALUES (?,?,?,?,?)",
            (h_id, agent_id, action, json.dumps({"details": details, "timestamp": time.time()}), time.time()))
        self.conn.commit()

    def get_history(self, agent_id):
        rows = self.conn.execute("SELECT * FROM history WHERE agent_id=? ORDER BY timestamp DESC", (agent_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_trust_chain(self, agent_id, depth=0, max_depth=5):
        if depth >= max_depth:
            return []
        delegations = self.conn.execute("SELECT * FROM delegations WHERE from_agent=? AND revoked=0",
                                        (agent_id,)).fetchall()
        chain = []
        for d in delegations:
            chain.append({
                "from": d['from_agent'],
                "to": d['to_agent'],
                "scope": d['scope'],
                "depth": depth
            })
            chain.extend(self.get_trust_chain(d['to_agent'], depth + 1, max_depth))
        return chain

    def close(self):
        self.conn.close()
