import os
import re


class MapParser:
    def __init__(self):
        self.sections = []
        self.symbols = []
        self.memory_regions = {}
        self.total_rom = 0
        self.total_ram = 0
        self.device_name = "Unknown Device"

    def parse(self, file_path):
        if not os.path.exists(file_path):
            return False

        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            header_chunk = f.read(4096)
            f.seek(0)
            content = f.read()

        if (
            "SEGGER ARM Linker" in header_chunk
            or "Sections by address:" in header_chunk
        ):
            return self._parse_ses(content)

        elif "armlink" in header_chunk or "Load Region" in header_chunk:
            return self._parse_keil(content)

        elif (
            "Memory Configuration" in header_chunk
            or "Archive member included to satisfy reference by file (symbol)"
            in header_chunk
        ):
            return self._parse_gcc(content)

        elif "Image Symbol Table" in content:
            return self._parse_keil(content)
        elif "Origin" in content and "Length" in content and "Attributes" in content:
            return self._parse_gcc(content)
        else:
            return False

    def _parse_ses(self, content):
        self.sections = []
        self.symbols = []
        self.memory_regions = {}
        self.total_rom = 0
        self.total_ram = 0

        lines = content.split("\n")

        # --- Phase 1: Parse Region Summary for Memory Config ---
        in_region_summary = False
        for line in lines:
            if "Region summary:" in line:
                in_region_summary = True
                continue
            if in_region_summary:
                if "Link complete" in line or not line.strip():
                    if line.strip() == "":
                        continue
                    in_region_summary = False
                    continue
                if line.strip().startswith("-") or line.strip().startswith("Name"):
                    continue

                parts = re.split(r"\s{2,}", line.strip())
                if len(parts) >= 3:
                    name = parts[0]
                    range_str = parts[1]
                    size_str = parts[2]

                    if "-" not in range_str:
                        continue

                    try:
                        start_hex = range_str.split("-")[0]
                        origin = int(start_hex, 16)
                        size = int(size_str.replace(" ", ""))

                        is_ram = False
                        if any(x in name.upper() for x in ["RAM", "DATA", "RW"]):
                            is_ram = True

                        self.memory_regions[name] = {
                            "origin": origin,
                            "length": size,
                            "type": "RAM" if is_ram else "ROM",
                        }

                        if is_ram:
                            self.total_ram += size
                        else:
                            self.total_rom += size
                    except ValueError:
                        continue

        # --- Phase 2: Parse Sections by Address for Symbols ---
        row_start_re = re.compile(r"^\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s+(.*)$")
        data_re = re.compile(r"([\d ]+)\s+([\d-]+)\s+([\w-]+)\s+([\w-]+)\s+(.+)$")

        in_section_table = False
        pending_name = None
        pending_addr = None

        for line in lines:
            if "Sections by address:" in line:
                in_section_table = True
                continue

            if in_section_table:
                if "Region summary:" in line:
                    in_section_table = False
                    break

                sline = line.strip()
                if not sline or sline.startswith("-") or sline.startswith("Range"):
                    continue
                if sline.startswith("***"):
                    continue

                row_match = row_start_re.match(line)
                if row_match:
                    start_hex, end_hex, remainder = row_match.groups()
                    addr = int(start_hex, 16)

                    data_match = data_re.search(remainder)
                    if data_match:
                        name_part = remainder[: data_match.start()].strip()
                        size_str, align, init, access, obj = data_match.groups()
                        self._add_ses_symbol(
                            name_part, addr, size_str, init, access, obj
                        )
                    else:
                        pending_name = remainder.strip()
                        pending_addr = addr
                        continue

                elif pending_name is not None:
                    data_match = data_re.search(line)
                    if data_match:
                        size_str, align, init, access, obj = data_match.groups()
                        self._add_ses_symbol(
                            pending_name, pending_addr, size_str, init, access, obj
                        )
                        pending_name = None
                        pending_addr = None

        self._detect_device_from_objects()
        return True

    def _add_ses_symbol(self, name, addr, size_str, init, access, obj):
        if "( ALIGN" in name or "ALIGN" in name or "UNUSED" in name:
            return

        try:
            size = int(size_str.replace(" ", ""))
            if size == 0:
                return

            type_ = "ROM"
            if "RW" in access or "ZI" in access:
                type_ = "RAM"
            elif "RO" in access or "RX" in access:
                type_ = "ROM"
            else:
                type_, _ = self._resolve_type_and_region(addr)

            # Re-resolve region based on address even if type is known from flags
            _, region_name = self._resolve_type_and_region(addr)

            self.symbols.append(
                {
                    "name": name,
                    "address": addr,
                    "size": size,
                    "object": obj.strip(),
                    "type": type_,
                    "region": region_name,
                }
            )
        except ValueError:
            pass

    def get_modules(self, region_filter=None):
        modules = {}
        target_symbols = self.symbols
        if region_filter:
            target_symbols = [
                s for s in self.symbols if s.get("region") == region_filter
            ]

        for s in target_symbols:
            obj_name = s["object"]
            base_obj = os.path.basename(obj_name)

            if "(" in base_obj and ")" in base_obj:
                parts = base_obj.split("(")
                inner = parts[1].split(")")[0]
                if inner.endswith(".o"):
                    base_obj = inner
                else:
                    base_obj = parts[0]

            if base_obj not in modules:
                modules[base_obj] = {
                    "name": base_obj,
                    "size": 0,
                    "symbols": [],
                    "address": float("inf"),
                }

            modules[base_obj]["size"] += s["size"]
            modules[base_obj]["symbols"].append(s)
            if s["address"] < modules[base_obj]["address"]:
                modules[base_obj]["address"] = s["address"]

        for m in modules.values():
            m["symbols"].sort(key=lambda x: x["size"], reverse=True)
            if m["address"] == float("inf"):
                m["address"] = 0

        return sorted(modules.values(), key=lambda x: x["size"], reverse=True)

    def get_modules_by_type(self, type_filter=None):
        modules = {}
        target_symbols = self.symbols
        if type_filter:
            type_filter = type_filter.upper()
            target_symbols = [s for s in self.symbols if s.get("type") == type_filter]

        for s in target_symbols:
            obj_name = s["object"]
            base_obj = os.path.basename(obj_name)

            if "(" in base_obj and ")" in base_obj:
                parts = base_obj.split("(")
                inner = parts[1].split(")")[0]
                if inner.endswith(".o"):
                    base_obj = inner
                else:
                    base_obj = parts[0]

            if base_obj not in modules:
                modules[base_obj] = {
                    "name": base_obj,
                    "size": 0,
                    "symbols": [],
                    "address": float("inf"),
                }

            modules[base_obj]["size"] += s["size"]
            modules[base_obj]["symbols"].append(s)
            if s["address"] < modules[base_obj]["address"]:
                modules[base_obj]["address"] = s["address"]

        for m in modules.values():
            m["symbols"].sort(key=lambda x: x["size"], reverse=True)
            if m["address"] == float("inf"):
                m["address"] = 0

        return sorted(modules.values(), key=lambda x: x["size"], reverse=True)

    def _detect_device_from_objects(self):
        candidates = []
        for s in self.symbols:
            lower_obj = s["object"].lower()
            if "startup_" in lower_obj or "system_" in lower_obj:
                match = re.search(r"(?:startup|system)_([a-zA-Z0-9]+)", lower_obj)
                if match:
                    candidates.append(match.group(1))
        if candidates:
            self.device_name = max(set(candidates), key=candidates.count).upper()

    def _should_ignore_section(self, name):
        return (
            name.startswith(".debug")
            or name.startswith(".comment")
            or name.startswith(".ARM.attributes")
        )

    def _clean_obj_path(self, path):
        # Handle library paths: "D:/.../libgcc.a(_arm_muldf3.o)" -> "libgcc.a"
        if "(" in path and ")" in path:
            # Extract library name
            lib_part = path.split("(")[0]
            return os.path.basename(lib_part)
        # Handle standard paths: "CMakeFiles/.../main.c.obj" -> "main.c.obj"
        return os.path.basename(path)

    def _parse_gcc(self, content):
        self.sections = []
        self.symbols = []
        self.memory_regions = {}
        self.total_rom = 0
        self.total_ram = 0

        # --- Phase 1: Parse Memory Configuration ---
        mem_config_match = re.search(
            r"Memory Configuration\s+Name\s+Origin\s+Length\s+Attributes\s+(.*?)\n\n",
            content,
            re.DOTALL,
        )
        if mem_config_match:
            lines = mem_config_match.group(1).strip().split("\n")
            for line in lines:
                parts = line.split()
                if len(parts) >= 3:
                    name = parts[0]
                    if name == "*default*":
                        continue

                    try:
                        origin = int(parts[1], 16)
                        length = int(parts[2], 16)
                        attributes = parts[3] if len(parts) > 3 else ""

                        is_ram = False
                        if "w" in attributes:
                            is_ram = True
                        elif "RAM" in name.upper() or "DATA" in name.upper():
                            is_ram = True

                        self.memory_regions[name] = {
                            "origin": origin,
                            "length": length,
                            "type": "RAM" if is_ram else "ROM",
                        }

                        if is_ram:
                            self.total_ram += length
                        else:
                            self.total_rom += length

                    except ValueError:
                        continue

        # --- Phase 2: Parse Linker Script and Memory Map (State Machine) ---
        lines = content.split("\n")
        start_idx = 0
        for i, line in enumerate(lines):
            if "Linker script and memory map" in line:
                start_idx = i + 1
                break

        # Regex for Data Line: "0x... 0x... Object"
        re_data = re.compile(r"^\s*(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(.*)$")
        # Regex for Section Name Only: ".text.main"
        re_section_name = re.compile(r"^\s*(\.[a-zA-Z0-9_\.\-]+)\s*$")

        pending_section = None

        for i in range(start_idx, len(lines)):
            line = lines[i].rstrip()
            if not line:
                continue

            # Safety check to stop if we hit other sections or end
            if line.startswith("OUTPUT(") or line.startswith("Cross Reference Table"):
                break

            # 1. Check for Data Line (Address + Size + Object)
            data_match = re_data.match(line)
            if data_match:
                addr_str, size_str, remainder = data_match.groups()
                size = int(size_str, 16)

                if size == 0:
                    pending_section = None
                    continue

                obj_raw = remainder.strip()
                name = pending_section if pending_section else "Unknown"

                # FILTER LOGIC:
                # 1. If Object is empty -> It's a Container (Output Section) -> SKIP
                # 2. If Object is "load address ..." -> It's a Container -> SKIP
                if not obj_raw or obj_raw.startswith("load address"):
                    pending_section = None
                    continue

                # Check strict filter
                if not self._should_ignore_section(name):
                    self._add_symbol(
                        name, addr_str, size_str, self._clean_obj_path(obj_raw)
                    )

                pending_section = None
                continue

            # 2. Check for "Section Name + Data" on one line
            # e.g. .text   0x0800...  0x100  main.o
            # Use simple split for this case
            parts = line.split()
            if (
                len(parts) >= 3
                and parts[1].startswith("0x")
                and parts[2].startswith("0x")
            ):
                if not parts[0].startswith(
                    "0x"
                ):  # Ensure first part is Name, not Address
                    try:
                        # Validate it's a size
                        int(parts[2], 16)
                        name = parts[0]

                        # Check strict filter
                        if (
                            name.startswith(".debug")
                            or name.startswith(".comment")
                            or name.startswith(".ARM.attributes")
                        ):
                            pending_section = None
                            continue

                        # Check Container (Empty object)
                        if len(parts) == 3:
                            continue  # No object part -> Container -> Skip

                        obj_str = " ".join(parts[3:])
                        if obj_str.startswith("load address"):
                            continue  # Container -> Skip

                        self._add_symbol(
                            name, parts[1], parts[2], self._clean_obj_path(obj_str)
                        )
                        pending_section = None
                        continue
                    except ValueError:
                        pass

            # 3. Check for Section Name Only (for next line's data)
            section_match = re_section_name.match(line)
            if section_match:
                pending_section = section_match.group(1)
                continue

            # 4. Check for *fill* (Special case)
            if "*fill*" in line:
                fill_parts = line.split()
                for idx, part in enumerate(fill_parts):
                    if (
                        part.startswith("0x")
                        and idx + 1 < len(fill_parts)
                        and fill_parts[idx + 1].startswith("0x")
                    ):
                        try:
                            s = int(fill_parts[idx + 1], 16)
                            if s > 0:
                                # We use the address as the 'name' or just *fill*
                                self._add_symbol(
                                    "*fill*",
                                    fill_parts[idx],
                                    fill_parts[idx + 1],
                                    "Linker Padding",
                                )
                        except:
                            pass
                continue

        self._detect_device_from_objects()
        return True

    def _parse_keil(self, content):
        self.sections = []
        self.symbols = []
        self.memory_regions = {}
        self.total_rom = 0
        self.total_ram = 0

        lines = content.split("\n")

        for line in lines:
            lr_m = re.search(
                r"Load Region (\w+) \(Base: (0x[0-9a-fA-F]+), Size: (0x[0-9a-fA-F]+)(?:, Max: (0x[0-9a-fA-F]+))?",
                line,
            )
            if lr_m:
                name, base, size, max_sz = lr_m.groups()
                if max_sz and int(max_sz, 16) != 0xFFFFFFFF:
                    region_size = int(max_sz, 16)
                else:
                    region_size = int(size, 16)

                is_rom = True
                if any(x in name.upper() for x in ["RAM", "DATA", "RW"]):
                    is_rom = False
                if any(x in name.upper() for x in ["ROM", "FLASH"]):
                    is_rom = True

                self.memory_regions[name] = {
                    "origin": int(base, 16),
                    "length": region_size,
                    "type": "ROM" if is_rom else "RAM",
                }
                if is_rom:
                    self.total_rom += region_size

            er_m = re.search(
                r"Execution Region (\w+) \((?:Exec base|Base): (0x[0-9a-fA-F]+),.*?Size: (0x[0-9a-fA-F]+)(?:, Max: (0x[0-9a-fA-F]+))?",
                line,
            )
            if er_m:
                name, base, size, max_sz = er_m.groups()
                if max_sz and int(max_sz, 16) != 0xFFFFFFFF:
                    region_size = int(max_sz, 16)
                else:
                    region_size = int(size, 16)

                is_ram = any(
                    x in name.upper() for x in ["RAM", "IRAM", "DATA", "RW", "ZI"]
                )

                self.memory_regions[name] = {
                    "origin": int(base, 16),
                    "length": region_size,
                    "type": "RAM" if is_ram else "ROM",
                }
                if is_ram:
                    self.total_ram += region_size

        has_symbol_table = (
            "Image Symbol Table" in content or "Global Symbols" in content
        )

        if has_symbol_table:
            in_symbol_table = False
            symbol_re = re.compile(
                r"^\s*(.*?)\s+(0x[0-9a-fA-F]{8})\s+.*?\s+(\d+)\s+([^\s]+\.o.*)$"
            )

            for line in lines:
                if "Image Symbol Table" in line or "Global Symbols" in line:
                    in_symbol_table = True
                    continue
                if "Memory Map of the image" in line:
                    in_symbol_table = False
                    continue

                if in_symbol_table:
                    match = symbol_re.match(line)
                    if match:
                        name, addr, size, obj = match.groups()
                        size_val = int(size)
                        if size_val > 0:
                            addr_val = int(addr, 16)
                            type_, region_name = self._resolve_type_and_region(addr_val)
                            self.symbols.append(
                                {
                                    "name": name.strip(),
                                    "address": addr_val,
                                    "size": size_val,
                                    "object": obj.strip(),
                                    "type": type_,
                                    "region": region_name,
                                }
                            )
        else:
            in_memory_map = False
            section_re = re.compile(
                r"^\s*(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(\w+)\s+(\w+)\s+(\d+)\s+(?:[*])?\s*(?:E\s+)?([^\s]+)\s+(.*)$"
            )

            for line in lines:
                if "Memory Map of the image" in line:
                    in_memory_map = True
                    continue
                if "Image Component Sizes" in line:
                    in_memory_map = False
                    continue

                if in_memory_map:
                    if (
                        "Base Addr" in line
                        or "Load Region" in line
                        or "Execution Region" in line
                    ):
                        continue

                    match = section_re.match(line)
                    if match:
                        addr, size, type_, attr, idx, name, obj = match.groups()
                        size_val = int(size, 16)
                        if size_val > 0:
                            addr_val = int(addr, 16)
                            rtype, region_name = self._resolve_type_and_region(addr_val)
                            self.symbols.append(
                                {
                                    "name": name.strip(),
                                    "address": addr_val,
                                    "size": size_val,
                                    "object": obj.strip(),
                                    "type": rtype,
                                    "region": region_name,
                                }
                            )

        if self.total_ram == 0:
            trw = re.search(r"Total RW  Size \(RW Data \+ ZI Data\)\s+(\d+)", content)
            if trw:
                self.total_ram = int(trw.group(1))

        self._detect_device_from_objects()
        return True

    def _add_section(self, name, addr, size):
        if self._should_ignore_section(name):
            return
        addr_val, size_val = int(addr, 16), int(size, 16)
        if size_val > 0:
            type_, region = self._resolve_type_and_region(addr_val)
            self.sections.append(
                {
                    "name": name,
                    "address": addr_val,
                    "size": size_val,
                    "type": type_,
                }
            )

    def _add_symbol(self, name, addr, size, obj):
        if self._should_ignore_section(name):
            return
        addr_val, size_val = int(addr, 16), int(size, 16)
        if size_val > 0:
            type_, region = self._resolve_type_and_region(addr_val)
            self.symbols.append(
                {
                    "name": name,
                    "address": addr_val,
                    "size": size_val,
                    "object": obj.strip(),
                    "type": type_,
                    "region": region,
                }
            )

    def _resolve_type_and_region(self, address):
        # 1. Check Memory Regions
        for name, region in self.memory_regions.items():
            if region["origin"] <= address < region["origin"] + region["length"]:
                rtype = region.get("type", "ROM")
                return rtype, name

        # 2. Heuristic
        rtype = "ROM"
        if 0x20000000 <= address < 0x30000000:
            rtype = "RAM"
        elif 0x10000000 <= address < 0x10010000:
            rtype = "RAM"
        elif 0x08000000 <= address < 0x09000000:
            rtype = "ROM"
        elif 0x00000000 <= address < 0x01000000:
            rtype = "ROM"

        return rtype, "Unknown"

    def get_memory_usage(self):
        usage = {
            "ROM": {"used": 0, "total": self.total_rom},
            "RAM": {"used": 0, "total": self.total_ram},
        }
        for s in self.symbols:
            if s["type"] in usage:
                usage[s["type"]]["used"] += s["size"]

        # Double check 'used' doesn't exceed 'total'
        for k in usage:
            if usage[k]["total"] < usage[k]["used"]:
                usage[k]["total"] = usage[k]["used"]
        return usage

    def get_regions_details(self):
        """Returns a list of regions with detailed usage stats."""
        # Initialize with defined regions
        regions = {}
        for name, r in self.memory_regions.items():
            regions[name] = {
                "name": name,
                "type": r["type"],
                "origin": r["origin"],
                "length": r["length"],
                "used": 0,
            }

        # Add Unknown region if needed
        unknown_region = {
            "name": "Unknown",
            "type": "Unknown",
            "origin": 0,
            "length": 0,
            "used": 0,
        }

        has_unknown = False

        for s in self.symbols:
            rname = s.get("region", "Unknown")
            if rname in regions:
                regions[rname]["used"] += s["size"]
            else:
                unknown_region["used"] += s["size"]
                has_unknown = True

        result = list(regions.values())
        if has_unknown and unknown_region["used"] > 0:
            result.append(unknown_region)

        return result
