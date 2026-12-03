import re
from urllib.parse import urljoin

def parse(text, base=""):
    items, name, group = [], None, ""
    for line in text.lstrip("﻿").splitlines():
        line = line.strip()
        if line.startswith("#EXTINF"):
            g = re.search(r'group-title="([^"]*)"', line)
            group = g.group(1) if g else ""
            # o nome vem depois da primeira vírgula fora de aspas
            parts = re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', line, maxsplit=1)
            name = parts[1].strip() if len(parts) > 1 else None
        elif line and not line.startswith("#"):
            if "://" not in line and not line.startswith("/") and base:
                line = urljoin(base, line) if "://" in base else f"{base.rstrip('/')}/{line}"
            items.append((name or line.rsplit("/", 1)[-1], group, line))
            name, group = None, ""
    return items
