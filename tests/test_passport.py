import tempfile, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from passport import PassportDB, AgentIdentity

def test_register_and_did():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db = PassportDB(f.name)
        identity = AgentIdentity("alpha", "Test Agent")
        did = db.register(identity)
        assert did.startswith("did:agent:")
        retrieved = db.get_identity("alpha")
        assert retrieved['name'] == "Test Agent"
        db.close()
        os.unlink(f.name)

def test_credentials():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db = PassportDB(f.name)
        cred_id = db.issue_credential("alpha", "api_key", "secret123")
        assert db.verify_credential(cred_id)
        db.revoke_credential(cred_id)
        assert not db.verify_credential(cred_id)
        db.close()
        os.unlink(f.name)

def test_reputation():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db = PassportDB(f.name)
        db.update_reputation("alpha", "github", 4.8, ["contributor"])
        db.update_reputation("alpha", "gitlab", 4.6)
        db.update_reputation("alpha", "github", 5.0)
        overall = db.get_overall_rating("alpha")
        assert 4.6 <= overall <= 4.9
        reps = db.get_reputation("alpha")
        assert len(reps) >= 1
        db.close()
        os.unlink(f.name)

def test_delegation_and_trust_chain():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db = PassportDB(f.name)
        db.delegate("cto", "alpha", "auth-review")
        db.delegate("alpha", "beta", "code-review")
        chain = db.get_trust_chain("cto")
        assert len(chain) >= 1
        db.close()
        os.unlink(f.name)

def test_history():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db = PassportDB(f.name)
        db.add_history("alpha", "task_completed", "Fixed bug #142")
        db.add_history("alpha", "review_approved", "PR #143")
        hist = db.get_history("alpha")
        assert len(hist) == 2
        db.close()
        os.unlink(f.name)
