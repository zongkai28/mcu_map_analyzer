import matplotlib.pyplot as plt
import io


def generate_report(parser, output_path=None, show_window=False):
    """
    Generates a summary image using Matplotlib.
    Layout:
    [ Title & Device Info ]
    [ ROM Pie ] [ RAM Pie ]
    [ Top 10 ROM Modules (Bar) ]
    [ Top 10 RAM Modules (Bar) ]

    Args:
        parser: MapParser instance with parsed data
        output_path: If provided, saves to file
        show_window: If True, displays in matplotlib window
    """
    usage = parser.get_memory_usage()
    rom_modules = parser.get_modules_by_type("ROM")[:10]
    ram_modules = parser.get_modules_by_type("RAM")[:10]

    # Setup Figure
    fig = plt.figure(figsize=(12, 14))
    fig.suptitle(
        f"Map Analysis Report: {parser.device_name}", fontsize=16, fontweight="bold"
    )

    # Grid Layout
    gs = fig.add_gridspec(3, 2)

    # 1. ROM Usage Pie
    ax_rom = fig.add_subplot(gs[0, 0])
    rom_used = usage["ROM"]["used"]
    rom_total = usage["ROM"]["total"]
    if rom_total > 0:
        sizes = [rom_used, rom_total - rom_used]
        labels = [
            f"Used\n{format_bytes(rom_used)}",
            f"Free\n{format_bytes(rom_total - rom_used)}",
        ]
        colors = ["#3f51b5", "#e0e0e0"]
        ax_rom.pie(
            sizes, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90
        )
        ax_rom.set_title(f"ROM Usage (Total: {format_bytes(rom_total)})")

    # 2. RAM Usage Pie
    ax_ram = fig.add_subplot(gs[0, 1])
    ram_used = usage["RAM"]["used"]
    ram_total = usage["RAM"]["total"]
    if ram_total > 0:
        sizes = [ram_used, ram_total - ram_used]
        labels = [
            f"Used\n{format_bytes(ram_used)}",
            f"Free\n{format_bytes(ram_total - ram_used)}",
        ]
        colors = ["#4caf50", "#e0e0e0"]
        ax_ram.pie(
            sizes, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90
        )
        ax_ram.set_title(f"RAM Usage (Total: {format_bytes(ram_total)})")

    # 3. Top 10 ROM Modules
    ax_rom_bar = fig.add_subplot(gs[1, :])
    if rom_modules:
        names = [m["name"] for m in rom_modules]
        sizes = [m["size"] for m in rom_modules]
        y_pos = range(len(names))

        ax_rom_bar.barh(y_pos, sizes, align="center", color="#3f51b5")
        ax_rom_bar.set_yticks(y_pos)
        ax_rom_bar.set_yticklabels(names)
        ax_rom_bar.invert_yaxis()  # labels read top-to-bottom
        ax_rom_bar.set_xlabel("Bytes")
        ax_rom_bar.set_title("Top 10 ROM Consumers (Object Files)")

        # Add text labels on bars
        for i, v in enumerate(sizes):
            ax_rom_bar.text(v + 10, i, format_bytes(v), va="center")

    # 4. Top 10 RAM Modules
    ax_ram_bar = fig.add_subplot(gs[2, :])
    if ram_modules:
        names = [m["name"] for m in ram_modules]
        sizes = [m["size"] for m in ram_modules]
        y_pos = range(len(names))

        ax_ram_bar.barh(y_pos, sizes, align="center", color="#4caf50")
        ax_ram_bar.set_yticks(y_pos)
        ax_ram_bar.set_yticklabels(names)
        ax_ram_bar.invert_yaxis()
        ax_ram_bar.set_xlabel("Bytes")
        ax_ram_bar.set_title("Top 10 RAM Consumers (Object Files)")

        for i, v in enumerate(sizes):
            ax_ram_bar.text(v + 10, i, format_bytes(v), va="center")

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])

    if show_window:
        plt.show()
    elif output_path:
        plt.savefig(output_path)
        print(f"Report saved to {output_path}")
    else:
        plt.close()
    plt.close(fig)


def format_bytes(size):
    for unit in ["B", "KB", "MB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def generate_report_detail(
    parser,
    output_path=None,
    show_window=False,
    max_modules_per_region=20,
    max_functions_per_module=10,
):
    """
    Generates a detailed memory usage visualization showing all regions, modules, and functions.

    Args:
        parser: MapParser instance with parsed data
        output_path: If provided, saves to file
        show_window: If True, displays in matplotlib window
        max_modules_per_region: Maximum number of modules to display per region
        max_functions_per_module: Maximum number of functions to display per module
    """
    import math
    import sys

    regions = parser.get_regions_details()
    usage = parser.get_memory_usage()

    if not regions:
        print("No memory regions found in map file.")
        return

    print(
        f"Processing {len(regions)} memory regions with {len(parser.symbols)} symbols..."
    )

    n_regions = len(regions)
    if n_regions <= 2:
        cols = 1
        rows = n_regions
    elif n_regions <= 4:
        cols = 2
        rows = math.ceil(n_regions / 2)
    else:
        cols = 2
        rows = math.ceil(n_regions / 2)

    fig = plt.figure(figsize=(16, rows * 8))
    fig.suptitle(
        f"Map Analysis Report: {parser.device_name}", fontsize=16, fontweight="bold"
    )
    gs = fig.add_gridspec(rows, cols, hspace=0.4, wspace=0.3)

    total_modules = 0
    for idx, region in enumerate(regions):
        if idx > 0 and idx % 5 == 0:
            print(f"  Processing region {idx + 1}/{n_regions} ({region['name']})...")

        if not region.get("name"):
            print(f"  Warning: Skipping region without name")
            continue

        ax = fig.add_subplot(gs[idx])
        modules = parser.get_modules(region["name"])[:max_modules_per_region]
        modules_to_plot = [m for m in modules if m["size"] > 0]

        total_modules += len(modules_to_plot)

        if not modules_to_plot:
            continue

        y_pos = range(len(modules_to_plot))
        module_names = [m["name"][:30] for m in modules_to_plot]
        module_sizes = [m["size"] for m in modules_to_plot]
        region_type = region["type"]
        colors = "#3f51b5" if region_type == "ROM" else "#4caf50"

        ax.barh(y_pos, module_sizes, align="center", color=colors)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(module_names, fontsize=8)
        ax.set_xlabel("Size (bytes)", fontsize=9)
        ax.set_title(
            f"{region['name']} ({region_type})\n{format_bytes(region['used'])} / {format_bytes(region['length'])}",
            fontsize=11,
            fontweight="bold",
        )
        ax.grid(axis="x", alpha=0.3)
        ax.invert_yaxis()

        for i, (m, v) in enumerate(zip(modules_to_plot, y_pos)):
            size_text = format_bytes(m["size"])
            ax.text(
                v + 100 if v < ax.get_xlim()[1] * 0.8 else 0,
                i,
                size_text,
                va="center",
                fontsize=7,
                color="#333333",
            )

    usage_text = "Memory Usage Summary:\n"
    for k in ["ROM", "RAM"]:
        if k in usage:
            u = usage[k]["used"]
            t = usage[k]["total"]
            pct = (u / t * 100) if t > 0 else 0
            usage_text += (
                f"{k}: {format_bytes(u)} / {format_bytes(t)} ({int(u / t * 100)}%)\n"
            )

    from matplotlib.patches import Rectangle

    props = dict(boxstyle="round", facecolor="wheat", alpha=0.5)
    fig.text(
        0.02,
        0.02,
        usage_text,
        transform=fig.transFigure,
        fontsize=9,
        verticalalignment="top",
        bbox=props,
        family="monospace",
        usetex=False,
    )

    plt.tight_layout()

    if show_window:
        plt.show()
    elif output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"Detailed report saved to {output_path}")
    else:
        plt.close()
    plt.close(fig)
