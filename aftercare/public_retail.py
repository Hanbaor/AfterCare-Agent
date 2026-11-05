"""Import the CC BY 4.0 UCI Online Retail corpus without fabricating currencies or identities."""

import hashlib
import io
import json
from datetime import datetime, timedelta
from decimal import Decimal
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import httpx
from .config import ROOT
from .db import db

URL = "https://archive.ics.uci.edu/static/public/352/online%2Bretail.zip"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def run():
    folder = ROOT / ".cache/retail"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "online-retail.zip"
    if not path.exists():
        temporary = path.with_suffix(".download")
        with httpx.stream(
            "GET", URL, timeout=120, follow_redirects=True, trust_env=False
        ) as response:
            response.raise_for_status()
            with temporary.open("wb") as target:
                for block in response.iter_bytes():
                    target.write(block)
        with ZipFile(temporary) as archive:
            assert any(n.endswith(".xlsx") for n in archive.namelist())
        temporary.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = ROOT / "data/manifests/uci-online-retail.json"
    if expected.exists() and json.loads(expected.read_text())["sha256"] != digest:
        raise RuntimeError("公开数据下载指纹与已提交版本不同，请核对来源版本。")
    with ZipFile(path) as package:
        name = next(n for n in package.namelist() if n.endswith(".xlsx"))
        with ZipFile(io.BytesIO(package.read(name))) as workbook:
            strings = [
                "".join(si.itertext())
                for si in ET.fromstring(workbook.read("xl/sharedStrings.xml"))
            ]
            with db() as connection:
                existing = connection.execute(
                    "SELECT count(*) n FROM retail_research.uci_transaction WHERE source_sha=%s",
                    (digest,),
                ).fetchone()["n"]
                if not existing:
                    with connection.cursor().copy(
                        "COPY retail_research.uci_transaction FROM STDIN"
                    ) as copy:
                        with workbook.open("xl/worksheets/sheet1.xml") as sheet:
                            for _, row in ET.iterparse(sheet, events=("end",)):
                                if row.tag != "{" + NS["s"] + "}row":
                                    continue
                                line = int(row.attrib["r"])
                                if line == 1:
                                    row.clear()
                                    continue
                                cells = {}
                                for cell in row:
                                    value = cell.find("s:v", NS)
                                    if value is None:
                                        continue
                                    content = value.text
                                    if cell.get("t") == "s":
                                        content = strings[int(content)]
                                    cells[
                                        "".join(
                                            c for c in cell.get("r", "") if c.isalpha()
                                        )
                                    ] = content
                                if cells:
                                    stamp = (
                                        datetime(1899, 12, 30)
                                        + timedelta(days=float(cells["E"]))
                                        if cells.get("E")
                                        else None
                                    )
                                    copy.write_row(
                                        (
                                            digest,
                                            line,
                                            cells.get("A"),
                                            cells.get("B"),
                                            cells.get("C"),
                                            int(cells["D"]) if cells.get("D") else None,
                                            stamp,
                                            Decimal(cells["F"])
                                            if cells.get("F")
                                            else None,
                                            cells.get("G"),
                                            cells.get("H"),
                                        )
                                    )
                                row.clear()
                stats = connection.execute(
                    """SELECT count(*) rows,count(distinct invoice) invoices,count(distinct stock_code) products,
                    count(distinct customer_code) customers,count(*) FILTER(WHERE customer_code IS NULL) missing_customer_rows,
                    count(*) FILTER(WHERE invoice ILIKE 'C%%') cancellation_rows,count(*) FILTER(WHERE quantity<0) negative_quantity_rows,
                    count(*) FILTER(WHERE unit_price_gbp<=0) nonpositive_price_rows,min(invoice_at) earliest,max(invoice_at) latest
                    FROM retail_research.uci_transaction WHERE source_sha=%s""",
                    (digest,),
                ).fetchone()
    manifest = {
        "source": "UCI Online Retail",
        "source_url": URL,
        "doi": "10.24432/C5BW33",
        "author": "Daqing Chen",
        "license": "CC BY 4.0",
        "synthetic": False,
        "currency": "GBP",
        "sha256": digest,
        "download_bytes": path.stat().st_size,
        "stats": stats,
    }
    report = ROOT / "data/manifests/uci-online-retail.json"
    report.parent.mkdir(exist_ok=True, parents=True)
    report.write_text(
        json.dumps(manifest, default=str, ensure_ascii=False, indent=2) + "\n"
    )
    print(report.read_text())


if __name__ == "__main__":
    run()
