import click


@click.group()
def cli():
    """AI-powered coding interview coach."""
    pass


@cli.command()
def start():
    """Start a new coaching session."""
    click.echo("Welcome to coding-coach! 🎓")
    click.echo("Pick a topic to get started: arrays, trees, graphs, etc.")


def main():
    cli()


if __name__ == "__main__":
    main()
