import pytest
import click


def test_group_command_alias_invocation(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.argument("env")
    def deploy(env):
        """Deploy the app."""
        click.echo(f"deploy:{env}")

    for name in ("deploy", "d", "dep"):
        res = runner.invoke(cli, [name, "prod"])
        assert res.exit_code == 0
        assert res.output.strip() == "deploy:prod"


def test_group_alias_help_formatting(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["co", "c"])
    def checkout():
        """Switch branches."""

    @cli.command()
    def status():
        """Show status."""

    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "checkout (co, c)" in res.output
    assert "status" in res.output
    # Canonical listing only; aliases should not appear as separate rows.
    assert res.output.count("Switch branches.") == 1


def test_group_alias_collision_raises(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["s"])
    def status():
        pass

    with pytest.raises(ValueError):
        @cli.command()
        def s():
            pass

    with pytest.raises(ValueError):
        @cli.command(aliases=["status"])
        def other():
            pass


def test_nested_group_aliases(runner):
    @click.group()
    def cli():
        pass

    @cli.group(aliases=["db"])
    def database():
        pass

    @database.command(aliases=["m"])
    def migrate():
        click.echo("migrated")

    res = runner.invoke(cli, ["db", "m"])
    assert res.exit_code == 0
    assert res.output.strip() == "migrated"
