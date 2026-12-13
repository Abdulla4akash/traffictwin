"""Run the same command line with `python -m traffictwin` as with `traffictwin`."""

from traffictwin.cli import app

if __name__ == "__main__":
    app(prog_name="traffictwin")
