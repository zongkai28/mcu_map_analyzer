import argparse
import sys

from src.parser import MapParser


def run_gui():
    from PySide6.QtWidgets import QApplication

    from src.app import ModernWindow

    app = QApplication(sys.argv)
    window = ModernWindow()
    window.show()
    sys.exit(app.exec())


def run_cli(args):
    parser = MapParser()
    if not parser.parse(args.input):
        print(f"Error: Could not parse file '{args.input}'")
        sys.exit(1)

    print(f"Successfully parsed '{args.input}'")
    print(f"Device: {parser.device_name}")

    if args.export:
        from src.reporter import generate_report, generate_report_detail

        if args.export is True:
            if args.detail:
                generate_report_detail(parser, show_window=True)
            else:
                generate_report(parser, show_window=True)
        else:
            if args.detail:
                generate_report_detail(parser, args.export)
            else:
                generate_report(parser, args.export)
    else:
        if args.detail:
            from src.reporter import generate_report_detail

            generate_report_detail(parser, show_window=True)
        else:
            usage = parser.get_memory_usage()
            print(f"ROM: {usage['ROM']['used']} / {usage['ROM']['total']} bytes")
            print(f"RAM: {usage['RAM']['used']} / {usage['RAM']['total']} bytes")


def main():
    # If no arguments provided, launch GUI
    if len(sys.argv) == 1:
        run_gui()
        return

    # Argument parsing
    parser = argparse.ArgumentParser(description="Map Analyzer Tool")
    parser.add_argument(
        "input",
        nargs="?",
        help="Input .map file path (positional argument for backward compatibility)",
    )
    parser.add_argument("--map", help="Explicitly specify the map file path")
    parser.add_argument(
        "--export",
        nargs="?",
        const=True,
        help="Export visualization to file or display in window (e.g., report.png or omit to show in window)",
    )
    parser.add_argument(
        "--detail",
        action="store_true",
        help="Generate detailed visualization showing all files and functions",
    )

    args = parser.parse_args()

    # Determine input path: prefer --map flag, fall back to positional argument
    input_path = args.map if args.map else args.input

    if input_path:
        args.input = input_path
        run_cli(args)
    else:
        run_gui()


if __name__ == "__main__":
    main()
