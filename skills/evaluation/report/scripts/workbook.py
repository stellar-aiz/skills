"""比較データのExcel投影。配布先に固有のライブラリを要求しないOOXML writer。"""
import json
import math
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
ET.register_namespace("", NS)


class Formula:
    """信頼された生成式と初期キャッシュ。回答文字列とは型で区別する。"""
    def __init__(self, expression, value, external=False, percentage=False):
        self.expression = expression.lstrip("=")
        self.value = value
        self.external = external
        self.percentage = percentage


class Header(list):
    pass


class Input(str):
    pass


class Assumption:
    def __init__(self, value):
        self.value = value


def element(parent, name, attrs=None, text=None):
    node = ET.SubElement(parent, "{" + NS + "}" + name, attrs or {})
    if text is not None:
        node.text = str(text)
    return node


def xml(node):
    return ET.tostring(node, encoding="utf-8", xml_declaration=True)


def column(index):
    result = ""
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def display(value):
    if isinstance(value, Assumption):
        return value.value
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def chunks(value):
    if isinstance(value, (Formula, Input, Assumption)):
        return [value]
    value = display(value)
    if not isinstance(value, str):
        return [value]
    # ExcelのUTF-16セル長上限。制御文字はXML表現不能なので可視エスケープする。
    value = "".join(c if ord(c) >= 32 or c in "\n\r\t" else f"\\u{ord(c):04x}" for c in value)
    parts, current, length = [], [], 0
    for char in value:
        units = 2 if ord(char) > 0xFFFF else 1
        if length + units > 30000:
            parts.append("".join(current))
            current, length = [], 0
        current.append(char)
        length += units
    return parts + ["".join(current)]


# レイアウトは上のセル型を使うため、型と文字列処理の定義後に読む。
from formula_tables import workbook_tables


def styles():
    root = ET.Element("{" + NS + "}styleSheet")
    formats = element(root, "numFmts", {"count": "2"})
    element(formats, "numFmt", {"numFmtId": "164", "formatCode": "#,##0.000"})
    element(formats, "numFmt", {"numFmtId": "165", "formatCode": "0.0%"})
    fonts = element(root, "fonts", {"count": "7"})
    for name, color, bold in (("Meiryo UI", "FF000000", False), ("Calibri", "FF3B82F6", False),
                              ("Meiryo UI", "FFFFFFFF", True), ("Meiryo UI", "FF000000", True),
                              ("Calibri", "FF000000", False), ("Calibri", "FF00B050", False),
                              ("Meiryo UI", "FF00B050", False)):
        font = element(fonts, "font")
        element(font, "sz", {"val": "11"})
        element(font, "name", {"val": name})
        element(font, "color", {"rgb": color})
        if bold:
            element(font, "b")
    fills = element(root, "fills", {"count": "5"})
    for pattern, color in (("none", None), ("gray125", None), ("solid", "FF051C2A"), ("solid", "FFD8E6FD"), ("solid", "FFFFFF00")):
        fill = element(element(fills, "fill"), "patternFill", {"patternType": pattern})
        if color:
            element(fill, "fgColor", {"rgb": color})
    borders = element(root, "borders", {"count": "3"})
    for style in (None, "dotted", "thin"):
        border = element(borders, "border")
        element(border, "left")
        element(border, "right")
        element(border, "top", {"style": "thin"} if style == "thin" else {})
        edge = element(border, "bottom", {"style": style} if style else {})
        if style:
            element(edge, "color", {"rgb": "FFCBD5E1"})
    base = element(root, "cellStyleXfs", {"count": "1"})
    element(base, "xf", {"numFmtId": "0", "fontId": "0", "fillId": "0", "borderId": "0"})
    xfs = element(root, "cellXfs", {"count": "19"})
    definitions = ((0, 0, 1, 0), (1, 0, 1, 3), (2, 2, 2, 0), (3, 0, 0, 0),
                   (1, 3, 1, 165), (1, 0, 1, 164), (0, 3, 1, 0), (0, 0, 0, 0), (4, 0, 1, 0),
                   (5, 0, 1, 3), (5, 0, 1, 164), (5, 3, 1, 165), (6, 0, 1, 0),
                   (4, 0, 1, 3), (4, 0, 1, 164), (4, 3, 1, 165), (0, 0, 1, 0), (0, 4, 1, 0), (1, 4, 1, 164))
    for index, (font, fill, border, numfmt) in enumerate(definitions):
        xf = element(xfs, "xf", {"numFmtId": str(numfmt), "fontId": str(font),
                                  "fillId": str(fill), "borderId": str(border), "xfId": "0",
                                  "applyAlignment": "1", "applyNumberFormat": "1"})
        element(xf, "alignment", {"vertical": "top", "wrapText": "0" if index == 7 else "1"})
    cell_styles = element(root, "cellStyles", {"count": "1"})
    element(cell_styles, "cellStyle", {"name": "Normal", "xfId": "0", "builtinId": "0"})
    dxfs = element(root, "dxfs", {"count": "2"})
    for color in ("FFFEE2E2", "FFE2F0D9"):
        fill = element(element(element(dxfs, "dxf"), "fill"), "patternFill", {"patternType": "solid"})
        element(fill, "fgColor", {"rgb": color})
        element(fill, "bgColor", {"rgb": color})
    return xml(root)


def sheet_xml(title, headers, rows, note, widths=None, percentages=(), conditional_rules=()):
    expanded = []
    for row in rows:
        parts = [chunks(v) for v in row]
        for index in range(max(map(len, parts), default=1)):
            # 長文の続きにも短い識別列を繰り返す。順序で連結できる。
            values = [p[index] if index < len(p) else p[0] if len(p) == 1 else None for p in parts]
            expanded.append(Header(values) if isinstance(row, Header) else values)
    if len(expanded) + 5 > 1048576:
        raise ValueError("Excel行数上限。sourceまたはケースを分けて報告する")
    root = ET.Element("{" + NS + "}worksheet")
    views = element(root, "sheetViews")
    view = element(views, "sheetView", {"workbookViewId": "0", "showGridLines": "0"})
    element(view, "pane", {"xSplit": "2", "ySplit": "5", "topLeftCell": "C6",
                           "activePane": "topLeft", "state": "frozen"})
    element(view, "selection", {"pane": "topLeft", "activeCell": "A1", "sqref": "A1"})
    cols = element(root, "cols")
    column_count = max([len(headers), *[len(r) for r in expanded]])
    for i in range(column_count):
        element(cols, "col", {"min": str(i + 1), "max": str(i + 1),
                               "width": str((widths or {}).get(i, 18)), "customWidth": "1"})
    data = element(root, "sheetData")

    def add_row(index, values, header=False, height=30, title_row=False):
        row = element(data, "row", {"r": str(index), "ht": str(height), "customHeight": "1"})
        for c, value in enumerate(values):
            assumption = isinstance(value, Assumption)
            formula = value if isinstance(value, Formula) else None
            if formula:
                value = chunks(formula.value)[0]
                value = "" if value is None else value
            value = display(value)
            if value is None:
                continue
            numeric = type(value) in (int, float)
            if numeric and not math.isfinite(value):
                raise ValueError("非有限数はExcelへ書けない")
            style = (2 if header else 3 if title_row else 4 if c in percentages and numeric else
                     1 if type(value) is int else 5 if numeric else 8 if str(value).isascii() else 0)
            if formula:
                style = (11 if formula.percentage else 9 if type(value) is int else 10 if numeric else 12) if formula.external else (
                    15 if formula.percentage else 13 if type(value) is int else 14 if numeric else 16)
            if isinstance(value, Input):
                style = 17
            if assumption:
                style = 18 if numeric else 17
            cell = element(row, "c", {"r": f"{column(c + 1)}{index}", "s": str(style),
                                       "t": "n" if numeric else "str" if formula else "inlineStr"})
            if formula:
                element(cell, "f", text=formula.expression)
                element(cell, "v", text=value)
            elif numeric:
                element(cell, "v", text=value)
            else:
                # 明示的な文字列セル。=,+,-,@で始まる回答も数式として評価されない。
                text = element(element(cell, "is"), "t", {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
                text.text = str(value)

    captions = {"Output_Summary": "スコアごとのサマリー", "Output_Comparison": "テストケース別の比較表",
                "Calc": "集計・前提値・計算", "Raw Data": "評価記録の元データ"}
    add_row(2, [captions.get(title, title)], title_row=True, height=20)
    add_row(3, [note], height=22)
    # 注記は空セル側へ流し、狭いA列で折り返して切れないようにする。
    data[-1][0].set("s", "7")
    def lines(row):
        """全角を幅2として、列幅で折り返したときの最大行数。"""
        result = 1
        for col, value in enumerate(row):
            value = display(value.value if isinstance(value, Formula) else value)
            if isinstance(value, str):
                width = (widths or {}).get(col, 18)
                needed = sum(max(1, math.ceil(sum(1 if ord(ch) < 128 else 2 for ch in part) / width))
                             for part in value.split("\n"))
                result = max(result, needed)
        return result

    def height(row, floor):
        return min(150, max(floor, lines(row) * 14 + 6))

    if title == "Output_Comparison":
        groups = [h.split("：", 1)[0] if h and "：出力" in h else None for h in headers]
        add_row(4, groups, title_row=True, height=22)
        names = [h.split("：", 1)[-1] if h else None for h in headers]
        add_row(5, names, header=True, height=height(names, 30))
    else:
        add_row(5, headers, header=True, height=height(headers, 30))
    for index, row in enumerate(expanded, 6):
        add_row(index, row, header=isinstance(row, Header),
                height=height(row, 30) if isinstance(row, Header) else 8 if not row else height(row, 22))
    if title in ("Output_Comparison", "Raw Data"):
        first_section = next((i for i, row in enumerate(expanded) if isinstance(row, Header)), len(expanded) + 1)
        end = max(5, 5 + min(len(expanded), first_section - 1))
        auto_filter = element(root, "autoFilter", {"ref": f"A5:{column(len(headers))}{end}"})
        for index, header in enumerate(headers):
            if header is None:
                element(auto_filter, "filterColumn", {"colId": str(index), "hiddenButton": "1", "showButton": "0"})
    for priority, (region, expression, dxf) in enumerate(conditional_rules, 1):
        formatting = element(root, "conditionalFormatting", {"sqref": region})
        rule = element(formatting, "cfRule", {"type": "expression", "dxfId": str(dxf), "priority": str(priority), "stopIfTrue": "1"})
        element(rule, "formula", text=expression)
    return xml(root)


def export_workbook(report, path, metric_names=None):
    tables = workbook_tables(report, metric_names)
    book = ET.Element("{" + NS + "}workbook")
    views = element(book, "bookViews")
    element(views, "workbookView", {"activeTab": "0"})
    sheets = element(book, "sheets")
    package_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    relationships = ET.Element("Relationships", xmlns=package_ns)
    types = ET.Element("Types", xmlns="http://schemas.openxmlformats.org/package/2006/content-types")
    ET.SubElement(types, "Default", Extension="rels", ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(types, "Default", Extension="xml", ContentType="application/xml")
    ET.SubElement(types, "Override", PartName="/xl/workbook.xml", ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    ET.SubElement(types, "Override", PartName="/xl/styles.xml", ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        names = []
        for i, (name, headers, rows, note, widths, percentages, conditional_rules, *extra) in enumerate(tables, 1):
            if extra:
                names.extend(extra[0])
            element(sheets, "sheet", {"name": name, "sheetId": str(i), "{" + REL + "}id": f"rId{i}"})
            ET.SubElement(relationships, "Relationship", Id=f"rId{i}", Type=REL + "/worksheet", Target=f"worksheets/sheet{i}.xml")
            ET.SubElement(types, "Override", PartName=f"/xl/worksheets/sheet{i}.xml", ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
            archive.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml(name, headers, rows, note, widths, percentages, conditional_rules))
        if names:
            definitions = element(book, "definedNames")
            for name, target in names:
                element(definitions, "definedName", {"name": name}, target)
        element(book, "calcPr", {"calcMode": "auto", "fullCalcOnLoad": "1", "forceFullCalc": "1"})
        ET.SubElement(relationships, "Relationship", Id="styles", Type=REL + "/styles", Target="styles.xml")
        archive.writestr("xl/_rels/workbook.xml.rels", xml(relationships))
        archive.writestr("xl/styles.xml", styles())
        archive.writestr("xl/workbook.xml", xml(book))
        archive.writestr("[Content_Types].xml", xml(types))
        root_rels = ET.Element("Relationships", xmlns=package_ns)
        ET.SubElement(root_rels, "Relationship", Id="rId1", Type=REL + "/officeDocument", Target="xl/workbook.xml")
        archive.writestr("_rels/.rels", xml(root_rels))
