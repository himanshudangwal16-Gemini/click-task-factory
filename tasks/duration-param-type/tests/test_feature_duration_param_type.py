from datetime import timedelta
import click


def test_duration_basic_and_composite(runner):
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cmd(timeout):
        click.echo(f"{int(timeout.total_seconds())}")

    for raw, expected in [("30s", "30"), ("5m", "300"), ("2h30m", "9000"), ("1d 2h", "93600")]:
        res = runner.invoke(cmd, ["--timeout", raw])
        assert res.exit_code == 0
        assert res.output.strip() == expected


def test_duration_milliseconds_and_fractional(runner):
    @click.command()
    @click.option("--delay", type=click.Duration())
    def cmd(delay):
        click.echo(f"{delay.total_seconds():.3f}")

    res1 = runner.invoke(cmd, ["--delay", "500ms"])
    assert res1.exit_code == 0
    assert res1.output.strip() == "0.500"

    res2 = runner.invoke(cmd, ["--delay", "1.5h"])
    assert res2.exit_code == 0
    assert res2.output.strip() == "5400.000"


def test_duration_bounds_and_negative(runner):
    @click.command()
    @click.option(
        "--ttl",
        type=click.Duration(min_value=timedelta(seconds=10), max_value=timedelta(minutes=5)),
    )
    def cmd(ttl):
        click.echo("ok")

    assert runner.invoke(cmd, ["--ttl", "5s"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "10m"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "-5s"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "60s"]).exit_code == 0

    @click.command()
    @click.option("--ttl", type=click.DURATION)
    def cmd_default(ttl):
        click.echo("ok")

    assert runner.invoke(cmd_default, ["--ttl", "-5s"]).exit_code == 2


def test_duration_allow_negative_and_invalid(runner):
    @click.command()
    @click.option("--offset", type=click.Duration(allow_negative=True))
    def cmd(offset):
        click.echo(f"{int(offset.total_seconds())}")

    res_neg = runner.invoke(cmd, ["--offset", "-2m30s"])
    assert res_neg.exit_code == 0
    assert res_neg.output.strip() == "-150"

    for bad in ["", "42", "10lightyears", "10s xyz"]:
        res_bad = runner.invoke(cmd, ["--offset", bad])
        assert res_bad.exit_code == 2
