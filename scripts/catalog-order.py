"""Replay the small catalog ordering change on the pinned mall source."""

from pathlib import Path

path = Path(
    ".runtime/mall-src/mall-portal/src/main/java/com/macro/mall/portal/service/impl/PmsPortalProductServiceImpl.java"
)
text = path.read_text()
text = text.replace(
    'example.setOrderByClause("sale desc");',
    'example.setOrderByClause("sale desc,id desc");',
)
text = text.replace(
    'example.setOrderByClause("price asc");',
    'example.setOrderByClause("price asc,id asc");',
)
text = text.replace(
    'example.setOrderByClause("price desc");',
    'example.setOrderByClause("price desc,id desc");',
)
text = (
    text.replace(
        "        return productMapper.selectByExample(example);",
        '        if (sort == 0) example.setOrderByClause("id asc");\n        return productMapper.selectByExample(example);',
    )
    if 'if (sort == 0) example.setOrderByClause("id asc");' not in text
    else text
)
needle = "        PmsProduct product = productMapper.selectByPrimaryKey(id);"
if (
    "if (product == null) throw new org.springframework.web.server.ResponseStatusException"
    not in text
):
    text = text.replace(
        needle,
        needle
        + "\n        if (product == null) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.NOT_FOUND);",
    )
path.write_text(text)
