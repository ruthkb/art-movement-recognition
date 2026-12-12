"""Image and page URLs for the visualizations."""
from __future__ import annotations

THUMB = "https://thumb.wikimedia.org/wikipedia/commons/thumb/"
UPLOAD = "https://upload.wikimedia.org/wikipedia/commons/"


def small_url(r: dict) -> str:
    """A ~250 px image for a tooltip (Commons thumbnail sizes are standard widths)."""
    u = r["image_url"].split("?")[0]
    if "thumb.wikimedia.org" in u:
        head, last = u.rsplit("/", 1)  # .../500px-Name.jpg or .../lossy-page1-500px-Name.tif.jpg
        if last.startswith("500px-") or "-500px-" in last:
            return head + "/" + last.replace("500px-", "250px-", 1)
        return u
    if "upload.wikimedia.org" in u and int(r["width"] or 0) > 250:
        path = u.split("/wikipedia/commons/", 1)[1]
        return f"{THUMB}{path}/250px-{path.rsplit('/', 1)[1]}"
    return u


def compact(r: dict) -> str:
    """Short form of small_url(r), expanded again by viz/scatter.html:
    t:<a/ab/Name.jpg>   -> THUMB a/ab/Name.jpg/250px-Name.jpg  (page: Commons File:Name.jpg)
    T:<rest>            -> THUMB rest, any other thumbnail form (page: Commons File:<3rd part>)
    o:<a/ab/Name.jpg>   -> UPLOAD a/ab/Name.jpg                 (page: Commons File:Name.jpg)
    m:<object id>|<url> -> url as is                            (page: the Met object page)
    """
    u = small_url(r)
    if r["source"] == "met":
        return f"m:{r['id'][1:]}|{u}"
    if u.startswith(THUMB):
        rest = u[len(THUMB):]
        parts = rest.split("/")
        if len(parts) == 4 and parts[3] == f"250px-{parts[2]}":
            return "t:" + "/".join(parts[:3])
        return "T:" + rest
    if u.startswith(UPLOAD):
        return "o:" + u[len(UPLOAD):]
    return "u:" + u
