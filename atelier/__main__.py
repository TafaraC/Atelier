import argparse
from .webhost import launch

def main():
    parser = argparse.ArgumentParser(description="Game Studio")
    parser.add_argument("--studio", action="store_true", help="Open the Studio design")
    parser.add_argument("--native", action="store_true", help="Open the legacy desktop editor")
    parser.add_argument("--browser", action="store_true", help="Open in your default browser")
    options = parser.parse_args()
    if options.native:
        from .app import Studio
        Studio(illustrated=True, plain=options.studio).mainloop()
    else:
        launch(options.studio, browser=options.browser)


if __name__ == "__main__":
    main()
