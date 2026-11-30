import json
import click


def test_help_json_option_command(runner):
    @click.command()
    @click.help_json_option()
    @click.option("--count", type=int, default=3, help="Number of items.")
    @click.option("--secret", hidden=True)
    @click.argument("target")
    def cli(count, secret, target):
        """Process TARGET."""

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert data["name"] == "cli"
    assert data["help"] == "Process TARGET."
    opt_names = [o["name"] for o in data["options"]]
    assert "count" in opt_names
    assert "secret" not in opt_names
    assert data["arguments"][0]["name"] == "target"
    assert data["arguments"][0]["required"] is True


def test_help_json_option_group_recursive(runner):
    @click.group()
    @click.help_json_option()
    def cli():
        """Root CLI."""

    @cli.command()
    @click.option("--verbose", is_flag=True)
    def run(verbose):
        """Run job."""

    @cli.command(hidden=True)
    def internal():
        """Hidden cmd."""

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert "run" in data["commands"]
    assert "internal" not in data["commands"]
    assert data["commands"]["run"]["options"][0]["name"] == "verbose"


def test_help_json_callable_default_is_safe(runner):
    @click.command()
    @click.help_json_option()
    @click.option("--token", default=lambda: "dyn")
    def cli(token):
        pass

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    token_opt = next(o for o in data["options"] if o["name"] == "token")
    assert token_opt["default"] is None
