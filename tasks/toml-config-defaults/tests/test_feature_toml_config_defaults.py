import json
import click


def test_config_file_toml_and_precedence(runner, tmp_path):
    cfg = tmp_path / "app.toml"
    cfg.write_text('host = "cfg.local"\nport = 9000\n', encoding="utf-8")

    @click.command()
    @click.config_file_option()
    @click.option("--host", default="default.local", envvar="APP_HOST")
    @click.option("--port", type=int, default=8000)
    def cli(host, port):
        click.echo(f"{host}:{port}")

    # Config overrides code default
    res_cfg = runner.invoke(cli, ["--config", str(cfg)])
    assert res_cfg.exit_code == 0
    assert res_cfg.output.strip() == "cfg.local:9000"

    # Envvar overrides config
    res_env = runner.invoke(cli, ["--config", str(cfg)], env={"APP_HOST": "env.local"})
    assert res_env.exit_code == 0
    assert res_env.output.strip() == "env.local:9000"

    # CLI overrides both envvar and config
    res_cli = runner.invoke(
        cli,
        ["--config", str(cfg), "--host", "cli.local", "--port", "7000"],
        env={"APP_HOST": "env.local"},
    )
    assert res_cli.exit_code == 0
    assert res_cli.output.strip() == "cli.local:7000"


def test_config_file_json_section_and_subcommands(runner, tmp_path):
    cfg = tmp_path / "pyproject.json"
    cfg.write_text(
        json.dumps({"tool": {"myapp": {"serve": {"workers": 4}}}}),
        encoding="utf-8",
    )

    @click.group()
    @click.config_file_option(section="tool.myapp")
    def cli():
        pass

    @cli.command()
    @click.option("--workers", type=int, default=1)
    def serve(workers):
        click.echo(f"workers={workers}")

    res = runner.invoke(cli, ["--config", str(cfg), "serve"])
    assert res.exit_code == 0
    assert res.output.strip() == "workers=4"


def test_config_file_invalid_format_and_syntax(runner, tmp_path):
    bad_ext = tmp_path / "app.yaml"
    bad_ext.write_text("host: x\n", encoding="utf-8")

    bad_toml = tmp_path / "broken.toml"
    bad_toml.write_text("host = [unclosed\n", encoding="utf-8")

    @click.command()
    @click.config_file_option()
    @click.option("--host", default="a")
    def cli(host):
        click.echo(host)

    assert runner.invoke(cli, ["--config", str(bad_ext)]).exit_code == 2
    assert runner.invoke(cli, ["--config", str(bad_toml)]).exit_code == 2


def test_config_file_is_eager_before_other_callbacks(runner, tmp_path):
    cfg = tmp_path / "eager.toml"
    cfg.write_text('host = "from-cfg"\n', encoding="utf-8")

    def inspect_default(ctx, param, value):
        if value:
            click.echo(f"seen={ctx.lookup_default('host')}")
        return value

    @click.command()
    @click.option("--check", is_flag=True, callback=inspect_default)
    @click.config_file_option()
    @click.option("--host", default="fallback")
    def cli(check, host):
        pass

    res = runner.invoke(cli, ["--check", "--config", str(cfg)])
    assert res.exit_code == 0
    assert "seen=from-cfg" in res.output
