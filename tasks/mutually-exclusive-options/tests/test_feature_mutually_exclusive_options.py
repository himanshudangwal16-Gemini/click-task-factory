import click


def test_mutually_exclusive_cli_conflict(runner):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, mutually_exclusive=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True, mutually_exclusive=["as_json"])
    def cmd(as_json, as_yaml):
        click.echo(f"{as_json},{as_yaml}")

    res_ok = runner.invoke(cmd, ["--json"])
    assert res_ok.exit_code == 0
    assert res_ok.output.strip() == "True,False"

    res_err = runner.invoke(cmd, ["--json", "--yaml"])
    assert res_err.exit_code == 2
    assert "mutually exclusive" in res_err.output
    assert "as_json" in res_err.output
    assert "as_yaml" in res_err.output


def test_mutually_exclusive_defaults_do_not_conflict(runner):
    @click.command()
    @click.option("--host", default="localhost", mutually_exclusive=["socket"])
    @click.option("--socket", default="/tmp/app.sock")
    def cmd(host, socket):
        click.echo(f"{host}|{socket}")

    res_default = runner.invoke(cmd, [])
    assert res_default.exit_code == 0
    assert res_default.output.strip() == "localhost|/tmp/app.sock"

    res_one = runner.invoke(cmd, ["--host", "127.0.0.1"])
    assert res_one.exit_code == 0

    res_both = runner.invoke(cmd, ["--host", "127.0.0.1", "--socket", "/var/run/s"])
    assert res_both.exit_code == 2
    assert "mutually exclusive" in res_both.output


def test_mutually_exclusive_asymmetric_declaration(runner):
    @click.command()
    @click.option("--fast", is_flag=True, mutually_exclusive=["thorough"])
    @click.option("--thorough", is_flag=True)
    def cmd(fast, thorough):
        click.echo("ok")

    res = runner.invoke(cmd, ["--fast", "--thorough"])
    assert res.exit_code == 2
    assert "fast" in res.output
    assert "thorough" in res.output


def test_mutually_exclusive_with_envvar(runner):
    @click.command()
    @click.option("--token", envvar="APP_TOKEN", mutually_exclusive=["keyfile"])
    @click.option("--keyfile")
    def cmd(token, keyfile):
        click.echo("ok")

    res_env_only = runner.invoke(cmd, [], env={"APP_TOKEN": "secret"})
    assert res_env_only.exit_code == 0

    res_conflict = runner.invoke(
        cmd, ["--keyfile", "id.pem"], env={"APP_TOKEN": "secret"}
    )
    assert res_conflict.exit_code == 2
    assert "mutually exclusive" in res_conflict.output


def test_mutually_exclusive_with_default_map(runner):
    @click.command()
    @click.option("--a", mutually_exclusive=["b"])
    @click.option("--b")
    def cmd(a, b):
        click.echo("ok")

    res = runner.invoke(cmd, ["--b", "2"], default_map={"a": "1"})
    assert res.exit_code == 2
    assert "mutually exclusive" in res.output
