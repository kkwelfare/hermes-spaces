"""Register a foreground server; loading the plugin never starts it."""


def setup(parser):
    parser.add_argument("--template", choices=["default", "classic"], default="default")
    parser.add_argument(
        "--weather",
        nargs=2,
        type=float,
        metavar=("LAT", "LON"),
        help="Opt in to Open-Meteo weather",
    )
    parser.add_argument("--area", default="地域", help="Weather label")
    parser.add_argument("--health-file", help="Private JSON with latest measurements")
    parser.add_argument("--port", type=int, default=9136)
    parser.add_argument("--origin", help="Exact browser origin, without trailing slash")
    parser.add_argument("--name", default="Hermes")
    parser.add_argument("--theme", choices=["night", "light"], default="night")
    parser.add_argument("--icon", help="Square PNG used as the app icon")


def start(args):
    from hermes_constants import get_hermes_home

    from .bridge import serve

    serve(get_hermes_home(), args)


def register(ctx):
    ctx.register_cli_command(
        "spaces", "Serve the private mobile chat PWA", setup, start
    )
