"""Passport CLI - Agent Identity & Reputation"""
import click, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from passport import PassportDB, AgentIdentity

@click.group()
def main():
    """Passport - Agent Identity & Reputation"""

@main.command()
def init():
    """Initialize Passport"""
    db = PassportDB()
    db.close()
    click.secho("Passport initialized", fg="green")

@main.command()
@click.argument("agent_id")
@click.option("--name", required=True)
@click.option("--public-key", default="")
def register(agent_id, name, public_key):
    """Register an agent identity"""
    db = PassportDB()
    identity = AgentIdentity(agent_id=agent_id, name=name, public_key=public_key)
    did = db.register(identity)
    db.add_history(agent_id, "registered", f"Identity created with DID {did}")
    db.close()
    click.secho(f"Registered {name} | DID: {did}", fg="green")

@main.command()
@click.argument("agent_id")
def verify(agent_id):
    """Verify an agent's identity"""
    db = PassportDB()
    identity = db.get_identity(agent_id)
    db.close()
    if identity:
        click.secho(f"✓ {identity['name']} | DID: did:agent:{agent_id[:16]}", fg="green")
    else:
        click.secho("✗ Identity not found", fg="red")

@main.command()
@click.argument("agent_id")
@click.option("--type", "cred_type", required=True)
@click.option("--value", required=True)
@click.option("--expires", default=0, type=float)
def credential(agent_id, cred_type, value, expires):
    """Issue a credential"""
    db = PassportDB()
    cred_id = db.issue_credential(agent_id, cred_type, value, expires)
    db.add_history(agent_id, "credential_issued", f"{cred_type}: {cred_id}")
    db.close()
    click.secho(f"Credential issued: {cred_id}", fg="green")

@main.command()
@click.argument("cred_id")
def revoke(cred_id):
    """Revoke a credential"""
    db = PassportDB()
    db.revoke_credential(cred_id)
    db.close()
    click.secho(f"Credential revoked: {cred_id}", fg="yellow")

@main.command()
@click.argument("agent_id")
@click.option("--platform", default="default")
@click.option("--rating", required=True, type=float)
@click.option("--achievements", default=None)
def rate(agent_id, platform, rating, achievements):
    """Rate an agent's reputation"""
    db = PassportDB()
    ach = achievements.split(",") if achievements else None
    db.update_reputation(agent_id, platform, rating, ach)
    db.add_history(agent_id, "rated", f"{platform}: {rating}")
    db.close()
    click.secho(f"Rated {agent_id}: {rating}★ on {platform}", fg="green")

@main.command()
@click.argument("agent_id")
def reputation(agent_id):
    """Show agent's reputation"""
    db = PassportDB()
    reps = db.get_reputation(agent_id)
    overall = db.get_overall_rating(agent_id)
    db.close()
    click.secho(f"Overall: {overall}★", fg="cyan", bold=True)
    for r in reps:
        click.echo(f"  {r['platform']}: {r['rating']}★ ({r['total_reviews']} reviews)")

@main.command()
@click.argument("from_agent")
@click.argument("to_agent")
@click.option("--scope", required=True)
def delegate(from_agent, to_agent, scope):
    """Delegate authority"""
    db = PassportDB()
    d_id = db.delegate(from_agent, to_agent, scope)
    db.add_history(from_agent, "delegated", f"To {to_agent}: {scope}")
    db.close()
    click.secho(f"Delegated: {from_agent} → {to_agent} ({scope})", fg="green")

@main.command()
@click.argument("agent_id")
def trust_chain(agent_id):
    """Show trust chain"""
    db = PassportDB()
    chain = db.get_trust_chain(agent_id)
    db.close()
    if not chain:
        click.echo("No trust chain")
    for link in chain:
        indent = "  " * link['depth']
        click.echo(f"{indent}{link['from']} → {link['to']} ({link['scope']})")

@main.command()
def demo():
    """Run demo"""
    click.secho("=== Passport Demo ===", fg="cyan", bold=True)
    db = PassportDB()
    for aid, name in [("alpha", "Agent-Alpha"), ("beta", "Agent-Beta"), ("cto", "Felix-CTO")]:
        db.register(AgentIdentity(aid, name))
        db.issue_credential(aid, "api_key", f"key_{aid}")
    db.update_reputation("alpha", "platform-a", 4.8, ["top-contributor"])
    db.update_reputation("alpha", "platform-b", 4.9, ["security-expert"])
    db.delegate("cto", "alpha", "auth-review")
    click.echo("Registered 3 agents with credentials and reputation")
    click.echo(f"Alpha overall rating: {db.get_overall_rating('alpha')}★")
    chain = db.get_trust_chain("cto")
    click.echo(f"Trust chain from Felix-CTO: {len(chain)} links")

if __name__ == "__main__":
    main()
