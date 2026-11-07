from pathlib import Path
from zipfile import ZipFile

jar = next(Path(".runtime/mall-src/mall-portal/target").glob("mall-portal-*.jar"))
with ZipFile(jar) as archive:
    assert (
        "BOOT-INF/classes/com/macro/mall/portal/controller/AfterCareBridge.class"
        in archive.namelist()
    )
    assert b"/returns/page" in archive.read(
        "BOOT-INF/classes/com/macro/mall/portal/controller/AfterCareBridge.class"
    )
    assert (
        "BOOT-INF/classes/com/macro/mall/portal/controller/AfterCareShop.class"
        in archive.namelist()
    )
    assert b"/agent-bridge/v1/**" in archive.read("BOOT-INF/classes/application.yml")
print("Bridge class and route verified", jar)
