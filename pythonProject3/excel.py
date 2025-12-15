from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
import re

class ExcelWriter:
    """Excel操作类（全局微软雅黑字体+自动列宽）"""

    def __init__(self, excel_path):
        self.excel_path = excel_path
        # 定义全局字体样式（加粗、微软雅黑、11号字）
        self.global_font = Font(name='微软雅黑', bold=False, size=14)
        self.rows_buffer=[]
        # 加载或创建Workbook
        try:
            self.wb = load_workbook(excel_path)
            self._apply_global_font()  # 对已有文件应用字体
        except FileNotFoundError:
            self.wb = Workbook()

        self.ws = self.wb.active
        self._set_default_style()  # 设置新单元格默认样式

    def _apply_global_font(self):
        """为整个工作簿应用字体样式"""
        for sheet in self.wb.worksheets:
            for row in sheet.iter_rows():
                for cell in row:
                    cell.font = self.global_font

    def _set_default_style(self):
        """设置新单元格的默认样式"""
        self.ws.sheet_format.defaultRowFont = self.global_font
        self.ws.sheet_format.defaultColFont = self.global_font

    def write_header(self, header_data):
        """写入表头（带加粗效果）"""
        if self.ws.max_row == 1 and all(cell.value is None for cell in self.ws[1]):
            for col_num, value in enumerate(header_data, start=1):
                cell = self.ws.cell(row=1, column=col_num, value=value)
                cell.font = Font(name='微软雅黑', bold=False, size=14)  # 表头12号字

    def append_data(self, data):
        """追加数据行（强制四位小数显示），数据暂存到缓冲区以待排序后写入"""
        value, differ, axis, place, front, basicdiffer, placeextra = data
        if differ != '':
            a, b = self._process_tolerance(differ, basicdiffer)
            a_num, b_num = float(a), float(b)
        else:
            a_num, b_num = basicdiffer, -basicdiffer
        usl = round(float(value) + a_num, 4)
        lsl = round(float(value) + b_num, 4)

        extensions = placeextra if isinstance(placeextra, (list, tuple)) else []
        rows = self._generate_rows(axis, place, front, usl, lsl, extensions)

        # 将生成的rows暂存到缓冲区，包含axis用于排序
        self.rows_buffer.extend(rows)

    def append_data1(self, data):
        """追加数据行（强制四位小数显示），数据暂存到缓冲区以待排序后写入"""
        unit,value, differ, axis, place, front, basicdiffer, placeextra = data
        if differ != '':
            a, b = self._process_tolerance(differ, basicdiffer)
            a_num, b_num = float(a), float(b)
        else:
            a_num, b_num = basicdiffer, -basicdiffer
        usl = round(float(value) + a_num, 4)
        lsl = round(float(value) + b_num, 4)

        extensions = placeextra if isinstance(placeextra, (list, tuple)) else []
        rows = self._generate_rows1(unit,axis, place, front, usl, lsl, extensions)

        # 将生成的rows暂存到缓冲区，包含axis用于排序
        self.rows_buffer.extend(rows)

    def append_data2(self, data):
        """追加数据行（强制四位小数显示），数据暂存到缓冲区以待排序后写入"""
        unit, value, differ, axis, place, front, basicdiffer, placeextra = data
        if differ != '':
            a, b = self._process_tolerance(differ, basicdiffer)
            a_num, b_num = float(a), float(b)
        else:
            a_num, b_num = basicdiffer, -basicdiffer
        usl = round(float(value) + a_num, 4)
        lsl = round(float(value) + b_num, 4)

        extensions = placeextra if isinstance(placeextra, (list, tuple)) else []
        rows = self._generate_rows2(unit, axis, place, front, usl, lsl, extensions)

        # 将生成的rows暂存到缓冲区，包含axis用于排序
        self.rows_buffer.extend(rows)

    # def save_sorted_data12(self):
    #     # 先按第3列排序，再按第2列数字排序
    #     sorted_rows = sorted(self.rows_buffer, key=lambda row: (
    #     row[2], float(row[1]) if row[1] and row[1].replace('.', '', 1).isdigit() else float('inf')))
    #
    #     for row in sorted_rows:
    #         self.ws.append(row)
    #         row_num = self.ws.max_row
    #         for col in range(1, len(row) + 1):
    #             self.ws.cell(row=row_num, column=col).font = Font(name='微软雅黑', size=14, bold=False)
    #         self.ws[f'E{row_num}'].number_format = '0.0000'
    #         self.ws[f'F{row_num}'].number_format = '0.0000'
    #         # 设置格式（略）
    #
    #     self.rows_buffer = []

    def save_sorted_data12(self):
        # 定义从字符串中提取数字部分的函数（用于排序）
        def extract_number(s):
            if not s:  # 空字符串视为无穷大，排在最后
                return float('inf')
            # 提取字符串中所有数字部分，取最后一个数字（如"A1-3"提取3，"B10"提取10）
            parts = re.findall(r'\d+', s)
            if parts:
                return float(parts[-1])  # 转为浮点数用于比较
            # 若没有数字，尝试直接转换整个字符串为数字（如"123"）
            return float(s) if s.replace('.', '', 1).isdigit() else float('inf')

        # 排序键：先按正反面（正面=0，反面=1），再按第3列，再按第2列的数字部分
        def get_sort_key(row):
            # 第4列（row[3]）是正反面信息，正面优先级高于反面
            face_order = 0 if str(row[3]).strip() == '正面' else 1
            # 第3列（row[2]）作为第二排序条件
            col3_value = str(row[2]).strip()
            # 第2列（row[1]）提取数字部分作为第三排序条件
            num_value = extract_number(row[1])
            return (face_order, col3_value, num_value)

        # 按自定义键排序
        sorted_rows = sorted(self.rows_buffer, key=get_sort_key)

        # 写入排序后的数据并设置格式
        for row in sorted_rows:
            self.ws.append(row)
            row_num = self.ws.max_row
            # 设置字体样式
            for col in range(1, len(row) + 1):
                self.ws.cell(row=row_num, column=col).font = Font(name='微软雅黑', size=14, bold=False)
            # 优化数字显示格式：整数去小数位，小数保留4位
            self.ws[f'E{row_num}'].number_format = '0.0000;-0.0000;0'
            self.ws[f'F{row_num}'].number_format = '0.0000;-0.0000;0'

        self.rows_buffer = []  # 清空缓冲区

    def save_sorted_data(self):
        """最终排序规则：字母相同时按数字部分数值排序（A1 < A16）"""
        import re

        def letters_to_num(s):
            """Excel列名转数字（兼容空值）"""
            num = 0
            for c in (s or "").upper():
                if not c.isalpha():
                    return 0
                num = num * 26 + (ord(c) - ord('A') + 1)
            return num

        def get_sort_key(row_data):
            axis_str = row_data[1]
            place = row_data[3]

            # 正反面优先级
            place_order = 0 if str(place).strip() == '正面' else 1

            # 分割前缀后缀
            if '-' in axis_str:
                prefix, suffix = axis_str.split('-', 1)
            else:
                prefix, suffix = axis_str, ""

            # 处理前缀数字
            try:
                prefix_num = int(prefix)
            except ValueError:
                prefix_num = float('inf')

            # 判断后缀是否以字母开头
            has_letter = re.match(r'^[A-Za-z]', suffix) is not None

            if has_letter:
                # 提取字母和数字部分
                match = re.match(r'^([A-Za-z]*)(\d*)', suffix)  # 关键修改：确保正确拆分
                letter_part = match.group(1) if match else ''
                number_part = match.group(2) if match else ''

                # 转换字母序值
                letter_value = letters_to_num(letter_part)
                # 转换数字部分为整数（空值视为0）
                try:
                    number_value = int(number_part) if number_part else 0
                except ValueError:
                    number_value = 0

                return (place_order, 1, letter_value, number_value, prefix_num)
            else:
                # 处理纯数字后缀
                try:
                    suffix_num = int(suffix) if suffix else 0
                except ValueError:
                    suffix_num = 0
                return (place_order, 0, suffix_num, prefix_num)

        # 排序并写入
        sorted_rows = sorted(self.rows_buffer, key=lambda row: get_sort_key(row))
        for row in sorted_rows:
            self.ws.append(row)
            row_num = self.ws.max_row
            for col in range(1, len(row) + 1):
                self.ws.cell(row=row_num, column=col).font = Font(name='微软雅黑', size=14, bold=False)
            self.ws[f'E{row_num}'].number_format = '0.0000'
            self.ws[f'F{row_num}'].number_format = '0.0000'
            # 设置格式（略）
        self.rows_buffer = []

    def _auto_adjust_columns(self):
        """自动列宽适配（考虑中文字符）"""
        for col in self.ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)

            # 计算列宽
            for cell in col:
                try:
                    text = str(cell.value) if cell.value else ""
                    # 中文算2单位，英文算1单位
                    width = sum(3 if '\u4e00' <= c <= '\u9fff' else 2 for c in text)+5
                    max_len = max(max_len, width)
                except:
                    continue

            # 设置列宽范围：8-40字符
            adjusted_width = min(max(max_len + 2, 8), 40)
            self.ws.column_dimensions[col_letter].width = adjusted_width

    def save(self):
        """保存文件（自动调整列宽）"""
        self._auto_adjust_columns()
        try:
            self.wb.save(self.excel_path)
        except PermissionError:
            raise RuntimeError("文件被占用，请关闭Excel后重试")

    # 以下为原有数据处理方法（保持逻辑不变）
    def _process_tolerance(self, differ, basicdiffer):
        if differ.strip():
            return [part.strip() for part in differ.split('/', 1)]
        return str(basicdiffer).strip(), str(basicdiffer).strip()

    def _generate_rows(self,axis, place, front, usl, lsl, extensions):
        rows = []
        base_row = [
            1,
            "",
            "",
            "正面" if int(front) == 1 else "反面",
            round(usl, 4),  # 保留4位小数
            round(lsl, 4),
            '',
            '',
            '', '', ''
        ]

        if not extensions:
            base_row[1] = f"{place}:{axis}距离"
            base_row[2] = place
            return [base_row]

        for ext in extensions:
            new_row = base_row.copy()
            new_row[1] = f"{place}-{ext}:{axis}距离"
            new_row[2] = f"{place}-{ext}"
            rows.append(new_row)
        return rows

    def _generate_rows1(self,unit, axis, place, front, usl, lsl, extensions):
        rows = []
        base_row = [
            unit.lower(),
            place,
            "",
            "正面" if int(front) == 1 else "反面",
            round(usl, 4),  # 保留4位小数
            round(lsl, 4),
        ]

        if not extensions:
            base_row[1] = f"{place}-{axis}"
            base_row[2] = place
            return [base_row]
        for i, ext in enumerate(extensions, 1):
            new_row = base_row.copy()
            new_row[2] = f"YP{i}"
            rows.append(new_row)
        return rows

    def _generate_rows2(self, unit, axis, place, front, usl, lsl, extensions):
        rows = []
        base_row = [
            unit.lower(),
            "",
            "",
            "正面" if int(front) == 1 else "反面",
            round(usl, 4),  # 保留4位小数
            round(lsl, 4),
        ]

        if not extensions:
            base_row[1] = f"{place}-{axis}"
            base_row[2] = place
            return [base_row]
        for ext in extensions:
            new_row = base_row.copy()
            new_row[1] = f"{ext}-{place}"
            new_row[2] = f"{ext}"
            rows.append(new_row)
        return rows


