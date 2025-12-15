import fitz
import re
from collections import defaultdict
import logging

logging.basicConfig(level=logging.ERROR)


class PrecisionLocationExtractor:
    def __init__(self):
        self.results = []
        self.model = []
        self.tolerance = 0.0
        self.x0 = 0
        self.x1 = 0
        # 带圈数字映射表
        self.circled_map = {
            '①': '1', '②': '2', '③': '3', '④': '4', '⑤': '5',
            '⑥': '6', '⑦': '7', '⑧': '8', '⑨': '9', '⑩': '10',
            '⑪': '11', '⑫': '12', '⑬': '13', '⑭': '14', '⑮': '15',
            '⑯': '16', '⑰': '17', '⑱': '18', '⑲': '19', '⑳': '20'
        }

        # 文本匹配规则
        self.loc_pattern = re.compile(r'^(\d{1,2}-\d{1,2}|\d{1,2})$')  # 位置标识
        self.num_pattern = re.compile(r'^\d+\.?\d*$')  # 数值
        self.diff_pattern = re.compile(r'^[+-]\d+\.?\d*$')  # 匹配如+5.5
        # 视觉参数
        self.target_color = (0, 255, 0)  # 绿色RGB值
        self.base_tolerance = 10  # 基础位置容差
        self.scale_factor = 2.0  # 字体大小比例因子
        self.config = ""
        self.unit = None

    def extract(self, file_path, config_text):
        self.config = config_text
        fronT, nofronT = self.smart_merge_green_lines(file_path)
        (self.x0, self.x1) = fronT

        """主提取入口"""
        doc = fitz.open(file_path)
        self.results = []

        for page in doc:
            elements = self._process_page(page)
            loc_index = self._build_index(elements['locations'])
            if self.unit and self.unit.lower() == "MM".lower():
                for num in elements['numbers']:
                    try:
                        value = float(num['text'])
                    except ValueError:
                        value = num['text']
                    result = {
                        "值": value,
                        "差": self._find_diff(num, elements),
                        "轴": self._determine_axis(num),
                        "位置": self._find_location(num, loc_index, elements['locations']),
                        "正面": num['front'],
                        "单位": self.unit
                    }
                    self.results.append(result)
            elif self.unit and self.unit.lower() == "UM".lower():
                for num in elements['numbers']:
                    try:
                        value = float(num['text']) * 1000
                    except ValueError:
                        logging.error(f"无法将文本'{num['text']}'转换为数值")
                        value = num['text']
                    result = {
                        "值": value,
                        "差": self._find_diff(num, elements),
                        "轴": self._determine_axis(num),
                        "位置": self._find_location(num, loc_index, elements['locations']),
                        "正面": num['front'],
                        "单位": self.unit
                    }
                    self.results.append(result)

    def _process_page(self, page):
        """精准提取参数及公差"""
        elements = defaultdict(list)

        # 绿色文本处理
        # 参数提取配置
        HEADER_KEYWORD = self.config
        PARAM_REGEX = re.compile(r'\b[A-Za-z](?=[A-Za-z\d]*\d)[A-Za-z\d]*\b')
        TOLERANCE_REGEX = re.compile(r'[±±]?\s*(\d+\.\d+)')  # 匹配0.05或±0.05
        UNIT = re.compile(r'单位\s*[:：]\s*([^\s,;]+)', flags=re.IGNORECASE)
        # 处理逻辑
        param_section = False  # 是否处于参数提取区

        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue

            for line in block["lines"]:
                # 处理绿色文本
                green_items = []
                for span in line["spans"]:
                    if self._is_green(span.get("color")):
                        print(f"\n=== 开始处理绿色文本: {span['text'].strip()} ===")  # 新增调试
                        item = self._create_element(span, elements)
                        green_items.append(span["text"].strip())

                # 处理非绿色文本
                non_green_text = " ".join([
                    span["text"].strip()
                    for span in line["spans"]
                    if not self._is_green(span.get("color"))
                ])
                # 单位提取逻辑
                if non_green_text and not self.unit:  # 如果还未找到单位，则尝试提取
                    unit_match = UNIT.search(non_green_text)
                    if unit_match:
                        self.unit = unit_match.group(1).strip()  # 提取并存储单位
                # 核心提取逻辑
                if HEADER_KEYWORD in non_green_text:
                    # 进入参数提取区
                    param_section = True
                    # 提取标题行内的参数
                    clean_text = non_green_text.split(HEADER_KEYWORD)[-1]
                    self.model.extend(PARAM_REGEX.findall(clean_text))
                    continue

                if param_section:
                    # 提取后续行的参数
                    if not non_green_text.strip():  # 遇到空行则结束
                        param_section = False
                    else:
                        self.model.extend(PARAM_REGEX.findall(non_green_text))

                # 提取公差（全页面扫描）
                if not self.tolerance:
                    tol_match = TOLERANCE_REGEX.search(non_green_text)
                    if tol_match and float(tol_match.group(1)) != 0:
                        self.tolerance = float(tol_match.group(1))

        # 参数去重
        self.model = list(set(self.model))

        # 对数值列表去重
        unique_numbers = []
        seen = set()  # 存储已处理的（文本+位置哈希）
        for num in elements['numbers']:
            # 用文本+四舍五入的x、y作为唯一标识
            key = (num['text'], round(num['x'], 2), round(num['y'], 2))
            if key not in seen:
                seen.add(key)
                unique_numbers.append(num)
        elements['numbers'] = unique_numbers  # 替换为去重后的列表

        return elements

    def _create_element(self, span, elements):
        """元素预处理（带圈数字独立识别）"""
        raw_text = span["text"].strip()
        print(f"原始文本: '{raw_text}'")  # 新增调试

        # 处理带圈数字与其他文本混合的情况
        processed_items = []
        current_pos = 0

        # 查找所有带圈数字的位置
        circled_positions = []
        for i, char in enumerate(raw_text):
            if char in self.circled_map:
                circled_positions.append(i)
                print(f"发现带圈数字 '{char}' 在位置 {i}")  # 新增调试

        # 分割文本
        print(f"带圈数字位置列表: {circled_positions}")  # 新增调试
        for i, pos in enumerate(circled_positions):
            # 提取带圈数字
            circled_digit = raw_text[pos]
            mapped_digit = self.circled_map[circled_digit]
            print(f"拆分带圈数字: '{circled_digit}' -> 映射为 '{mapped_digit}'")  # 新增调试

            # 提取带圈数字后面的文本（如果有）
            next_pos = circled_positions[i + 1] if i + 1 < len(circled_positions) else len(raw_text)
            following_text = raw_text[pos + 1:next_pos].strip()
            print(f"带圈数字 '{circled_digit}' 后续文本: '{following_text}' (位置 {pos+1} 到 {next_pos-1})")  # 新增调试

            # 创建带圈数字元素
            circled_item = {
                "text": mapped_digit,
                "x": span["bbox"][1] + (pos - current_pos) * span["size"] * 0.6,  # 估算位置
                "y": (span["bbox"][0] + span["bbox"][2]) / 2,
                "font_size": span["size"],
                "bbox": span["bbox"],
                "front": ((span["bbox"][1] + span["bbox"][3]) / 2) > 0 and (
                        (span["bbox"][1] + span["bbox"][3]) / 2) < self.x1
            }
            processed_items.append(circled_item)
            print(f"创建带圈数字元素: {circled_item['text']} (位置 x={circled_item['x']:.2f})")  # 新增调试

            # 如果有后续文本，创建新元素
            if following_text:
                following_item = {
                    "text": following_text,
                    "x": span["bbox"][1] + (pos - current_pos + 1) * span["size"] * 0.6,  # 估算位置
                    "y": (span["bbox"][0] + span["bbox"][2]) / 2,
                    "font_size": span["size"],
                    "bbox": span["bbox"],
                    "front": ((span["bbox"][1] + span["bbox"][3]) / 2) > 0 and (
                            (span["bbox"][1] + span["bbox"][3]) / 2) < self.x1
                }
                processed_items.append(following_item)
                print(f"创建后续文本元素: '{following_text}' (位置 x={following_item['x']:.2f})")  # 新增调试

            current_pos = next_pos
            print(f"当前拆分位置更新为: {current_pos}")  # 新增调试

        # 如果没有带圈数字或有剩余文本，创建原始文本元素
        remaining_text = raw_text[current_pos:] if current_pos < len(raw_text) else ""
        if not circled_positions:
            print(f"无带圈数字，处理完整文本: '{raw_text}'")  # 新增调试
            clean_text = ''.join([self.circled_map.get(c, c) for c in raw_text])
            processed_items.append({
                "text": clean_text.replace(",", ""),
                "x": (span["bbox"][1] + span["bbox"][3]) / 2,
                "y": (span["bbox"][0] + span["bbox"][2]) / 2,
                "font_size": span["size"],
                "bbox": span["bbox"],
                "front": ((span["bbox"][1] + span["bbox"][3]) / 2) > 0 and (
                        (span["bbox"][1] + span["bbox"][3]) / 2) < self.x1
            })
            print(f"创建完整文本元素: '{clean_text}'")  # 新增调试
        elif current_pos < len(raw_text):
            print(f"处理剩余文本: 位置 {current_pos} 到 {len(raw_text)-1} -> '{remaining_text}'")  # 新增调试
            clean_text = ''.join([self.circled_map.get(c, c) for c in remaining_text])
            processed_items.append({
                "text": clean_text.replace(",", ""),
                "x": (span["bbox"][1] + span["bbox"][3]) / 2,
                "y": (span["bbox"][0] + span["bbox"][2]) / 2,
                "font_size": span["size"],
                "bbox": span["bbox"],
                "front": ((span["bbox"][1] + span["bbox"][3]) / 2) > 0 and (
                        (span["bbox"][1] + span["bbox"][3]) / 2) < self.x1
            })
            print(f"创建剩余文本元素: '{clean_text}'")  # 新增调试

        # 分类处理后的项目
        for item in processed_items:
            self._classify_element(item, elements)

        print(f"=== 文本处理完成 ===")  # 新增调试
        return processed_items[0] if processed_items else None

    def _classify_element(self, item, elements):
        """元素分类逻辑"""
        text = item["text"]
        print(f"分类元素: {text}")  # 调试信息

        # 位置标识
        if self.loc_pattern.match(text):
            print(f"分类为位置: {text}")
            elements['locations'].append(item)
            return

        # 差值识别
        diff_match = re.match(r'^([+-]|\xb1)(\d+\.?\d*)$', text)
        if diff_match:
            sign, value = diff_match.groups()
            print(f"分类为差值: {text} (符号: {sign}, 值: {value})")
            if sign == '+':
                elements['positive_diffs'].append(item)
            elif sign == '-':
                elements['negative_diffs'].append(item)
            else:
                # 创建新的正差值和负差值项
                positive_item = {"text": f"+{value}", "x": item["x"], "y": item["y"], "axis": item.get("axis"),
                                 "font_size": item.get("font_size")}
                negative_item = {"text": f"-{value}", "x": item["x"], "y": item["y"], "axis": item.get("axis"),
                                 "font_size": item.get("font_size")}
                elements['positive_diffs'].append(positive_item)
                elements['negative_diffs'].append(negative_item)
            return

        # 数值识别
        try:
            # 尝试将文本转换为浮点数
            float_value = float(text)
            # 去重检查：通过文本+位置（x、y）判断是否重复
            is_duplicate = False
            for existing in elements['numbers']:
                # 文本相同且位置接近（容差为字体大小的10%）
                if (existing['text'] == text and
                        abs(existing['x'] - item['x']) < item['font_size'] * 0.1 and
                        abs(existing['y'] - item['y']) < item['font_size'] * 0.1):
                    is_duplicate = True
                    break
            if not is_duplicate:
                print(f"分类为数值: {text} (转换值: {float_value})")
                elements['numbers'].append(item)
            else:
                print(f"重复数值，跳过: {text}")
            return
        except ValueError:
            # 无法转换为浮点数，跳过
            print(f"无法分类: {text}")
            return

    def _build_index(self, locations):
        """构建位置索引"""
        index = defaultdict(list)
        for loc in locations:
            sector = int(loc['x'] // (loc['bbox'][2] / 4))  # 横向分4区
            index_key = (sector, round(loc['y']))
            index[index_key].append(loc)
        return index

    def _find_location(self, num, index, all_locs):
        """多阶段递进式位置匹配，确保位置标识在数值的左侧（X轴）或上方（Y轴）"""
        w = num['font_size']
        x, y = num['x'], num['y']
        axis = self._determine_axis(num)  # 获取当前数值的轴向

        # 关键：根据轴向筛选数值一侧的位置标识
        if axis == "X":
            # X轴：位置标识必须在数值左侧（x坐标 < 数值x坐标）
            valid_locs = [loc for loc in all_locs if loc['x'] < x]
        else:
            # Y轴：位置标识必须在数值上方（y坐标 < 数值y坐标，因Y轴向下递增）
            valid_locs = [loc for loc in all_locs if loc['y'] < y]

        # 如果没有符合条件的位置标识，返回原始逻辑结果（兼容特殊情况）
        if not valid_locs:
            if axis == "X":
                logging.warning(f"X轴数值 {num['text']} 左侧无位置标识，使用原始匹配")
            else:
                logging.warning(f"Y轴数值 {num['text']} 上方无位置标识，使用原始匹配")
            valid_locs = all_locs

        # 多阶段搜索
        search_steps = [
            {'phase': 1, 'x_tol': w * 1, 'y_tol': w * 1, 'max_dist': w * 5},  # 精准匹配
            {'phase': 2, 'x_tol': w * 2, 'y_tol': w * 2, 'max_dist': w * 10},  # 宽松匹配
            {'phase': 3, 'x_tol': w * 4, 'y_tol': w * 4, 'max_dist': w * 20},  # 全局匹配
            {'phase': 4, 'x_tol': float('inf'), 'y_tol': float('inf'), 'max_dist': float('inf')}  # 终极匹配
        ]

        for step in search_steps:
            if axis == "X":
                # X轴：左侧搜索，水平方向优先
                candidates = [
                    loc for loc in valid_locs
                    if (x - step['x_tol'] < loc['x'] < x)  # 仅左侧
                       and abs(loc['y'] - y) < step['y_tol']
                ]
            else:
                # Y轴：上方搜索，垂直方向优先
                candidates = [
                    loc for loc in valid_locs
                    if (y - step['y_tol'] < loc['y'] < y)  # 仅上方
                       and abs(loc['x'] - x) < step['x_tol']
                ]

            # 动态距离过滤
            valid = [
                loc for loc in candidates
                if abs(loc['x'] - x) + abs(loc['y'] - y) < step['max_dist']
            ]

            if valid:
                # 智能排序：优先同轴近邻，次选总距离
                valid.sort(key=lambda loc: (
                    abs(loc['x'] - x) if axis == "X" else abs(loc['y'] - y),
                    abs(loc['x'] - x) + abs(loc['y'] - y)
                ))
                best = valid[0]
                return best['text']

        # 若无符合条件的，返回最近的（兼容异常情况）
        all_sorted = sorted(valid_locs,
                            key=lambda loc: abs(loc['x'] - x) + abs(loc['y'] - y))
        return all_sorted[0]['text'] if all_sorted else ""

    def _find_diff(self, num, elements, debug=True):
        """优化后的差值匹配逻辑，确保差值在数值的右侧（X轴）或下方（Y轴）"""
        pos_diffs = elements.get('positive_diffs', [])
        neg_diffs = elements.get('negative_diffs', [])
        if not pos_diffs or not neg_diffs:
            if debug:
                print(f"数值 {num['text']} 没有找到任何差值数据")
            return ""  # 若没有差值数据，直接返回空

        x, y = num['x'], num['y']
        font_size = num.get('font_size', 10)
        axis = self._determine_axis(num).upper()  # 确保轴方向正确
        num_text = num['text']  # 数值文本，用于调试标识

        # 关键：根据轴向筛选数值另一侧的差值
        if axis == "X":
            # X轴：差值必须在数值右侧（x坐标 > 数值x坐标）
            pos_candidates = [p for p in pos_diffs if p['x'] > x]
            neg_candidates = [n for n in neg_diffs if n['x'] > x]
        else:
            # Y轴：差值必须在数值下方（y坐标 > 数值y坐标，因Y轴向下递增）
            pos_candidates = [p for p in pos_diffs if p['y'] > y]
            neg_candidates = [n for n in neg_diffs if n['y'] > y]

        if debug:
            print(f"\n[差值筛选] 轴向 {axis}，数值 {num_text} 仅保留{'右侧' if axis == 'X' else '下方'}的差值")
            print(f"符合条件的正差值: {[p['text'] for p in pos_candidates]}")
            print(f"符合条件的负差值: {[n['text'] for n in neg_candidates]}")

        # 动态调整搜索参数（基于字体大小的比例计算）
        base_range = font_size * 4  # 基础搜索范围
        cross_range = font_size * 2  # 交叉方向容差
        pair_distance = font_size * 2.5  # 正负差值对之间的最大距离

        if debug:
            print(f"\n{'=' * 50}")
            print(f"开始匹配数值: {num_text} (x={x:.2f}, y={y:.2f}, 字体大小={font_size:.2f}, 轴={axis})")
            print(f"搜索参数: 基础范围={base_range:.2f}, 交叉容差={cross_range:.2f}, 成对距离={pair_distance:.2f}")

        # 区分轴向的搜索范围（在已筛选的候选中进一步过滤）
        if axis == 'X':
            # X轴：右侧水平方向搜索
            pos_candidates = [
                p for p in pos_candidates
                if abs(p['x'] - x) < base_range  # 水平方向
                   and abs(p['y'] - y) < cross_range  # 垂直方向容错
            ]
            neg_candidates = [
                n for n in neg_candidates
                if abs(n['x'] - x) < base_range
                   and abs(n['y'] - y) < cross_range
            ]
        else:  # Y轴
            # Y轴：下方垂直方向搜索
            pos_candidates = [
                p for p in pos_candidates
                if abs(p['y'] - y) < base_range  # 垂直方向
                   and abs(p['x'] - x) < cross_range  # 水平方向容错
            ]
            neg_candidates = [
                n for n in neg_candidates
                if abs(n['y'] - y) < base_range
                   and abs(n['x'] - x) < cross_range
            ]

        if debug:
            print(f"\n候选正差值 ({len(pos_candidates)}个):")
            for i, p in enumerate(pos_candidates):
                print(f"  正差值{i + 1}: {p['text']} (x={p['x']:.2f}, y={p['y']:.2f})")
            print(f"候选负差值 ({len(neg_candidates)}个):")
            for i, n in enumerate(neg_candidates):
                print(f"  负差值{i + 1}: {n['text']} (x={n['x']:.2f}, y={n['y']:.2f})")

        # 多阶段匹配策略
        # 阶段1: 严格匹配（同轴向近距离）
        valid_pairs = []
        for pos in pos_candidates:
            for neg in neg_candidates:
                # 计算正负差值对之间的距离（确保成对出现）
                pair_dist = ((pos['x'] - neg['x']) ** 2 + (pos['y'] - neg['y']) ** 2) ** 0.5

                # 调试输出成对距离检查
                if debug:
                    print(f"\n检查差值对: {pos['text']} 和 {neg['text']}")
                    print(f"  成对距离: {pair_dist:.2f} (阈值: {pair_distance:.2f})")

                if pair_dist > pair_distance:
                    if debug:
                        print(f"  跳过：成对距离超过阈值")
                    continue  # 不是成对的差值

                # 计算与目标数值的距离
                pos_dist = ((pos['x'] - x) ** 2 + (pos['y'] - y) ** 2) ** 0.5
                neg_dist = ((neg['x'] - x) ** 2 + (neg['y'] - y) ** 2) ** 0.5
                num_dist = (pos_dist + neg_dist) / 2  # 平均距离

                # 轴向权重调整（同方向权重更高）
                axis_factor = 1.0
                if axis == 'X':
                    axis_factor = 0.8 if abs(pos['x'] - x) < abs(pos['y'] - y) else 1.2
                else:
                    axis_factor = 0.8 if abs(pos['y'] - y) < abs(pos['x'] - x) else 1.2

                # 计算轴向对齐度
                axial_align = abs(pos[axis.lower()] - neg[axis.lower()])

                # 调试输出距离和评分
                if debug:
                    print(f"  正差值距离数值: {pos_dist:.2f}")
                    print(f"  负差值距离数值: {neg_dist:.2f}")
                    print(f"  平均距离: {num_dist:.2f}")
                    print(f"  轴向因子: {axis_factor:.1f}")
                    print(f"  综合评分: {num_dist * axis_factor:.2f}")
                    print(f"  轴向对齐度: {axial_align:.2f}")
                    print(f"  添加到有效配对列表")

                valid_pairs.append({
                    'pair': (pos, neg),
                    'score': num_dist * axis_factor,  # 综合评分（越低越好）
                    'axial_alignment': axial_align,  # 轴向对齐度
                    'pos_text': pos['text'],
                    'neg_text': neg['text']
                })

        # 阶段2: 扩展匹配（放宽成对距离限制）
        if not valid_pairs:
            if debug:
                print(f"\n阶段1未找到有效配对，进入阶段2（放宽成对距离限制）")
            for pos in pos_candidates:
                for neg in neg_candidates:
                    pair_dist = ((pos['x'] - neg['x']) ** 2 + (pos['y'] - neg['y']) ** 2) ** 0.5
                    if pair_dist > pair_distance * 2:  # 放宽到2倍距离
                        if debug:
                            print(
                                f"  跳过 {pos['text']} 和 {neg['text']}: 距离 {pair_dist:.2f} 超过放宽阈值 {pair_distance * 2:.2f}")
                        continue

                    pos_dist = ((pos['x'] - x) ** 2 + (pos['y'] - y) ** 2) ** 0.5
                    neg_dist = ((neg['x'] - x) ** 2 + (neg['y'] - y) ** 2) ** 0.5
                    num_dist = (pos_dist + neg_dist) / 2

                    axial_align = abs(pos[axis.lower()] - neg[axis.lower()])

                    if debug:
                        print(f"\n扩展匹配: {pos['text']} 和 {neg['text']}")
                        print(f"  成对距离: {pair_dist:.2f} (放宽阈值: {pair_distance * 2:.2f})")
                        print(f"  平均距离: {num_dist:.2f}")
                        print(f"  综合评分: {num_dist * 1.5:.2f} (扩展权重)")

                    valid_pairs.append({
                        'pair': (pos, neg),
                        'score': num_dist * 1.5,  # 扩展匹配评分权重稍高
                        'axial_alignment': axial_align,
                        'pos_text': pos['text'],
                        'neg_text': neg['text']
                    })

        # 结果筛选与排序
        if valid_pairs:
            if debug:
                print(f"\n有效配对列表 ({len(valid_pairs)}个):")
                for i, p in enumerate(valid_pairs):
                    print(
                        f"  配对{i + 1}: {p['pos_text']}/{p['neg_text']} 对齐度: {p['axial_alignment']:.2f} 评分: {p['score']:.2f}")

            # 优先选择轴向对齐好且综合评分低的结果
            valid_pairs.sort(key=lambda p: (p['axial_alignment'], p['score']))

            if debug:
                print(f"\n排序后的配对列表:")
                for i, p in enumerate(valid_pairs):
                    print(
                        f"  排序{i + 1}: {p['pos_text']}/{p['neg_text']} 对齐度: {p['axial_alignment']:.2f} 评分: {p['score']:.2f}")

            best = valid_pairs[0]
            best_pos, best_neg = best['pair']

            # 验证最佳匹配是否在合理范围内
            final_dist = ((best_pos['x'] - x) ** 2 + (best_pos['y'] - y) ** 2) ** 0.5
            if debug:
                print(
                    f"\n最佳候选: {best['pos_text']}/{best['neg_text']} 距离数值: {final_dist:.2f} (阈值: {font_size * 5:.2f})")

            if final_dist < font_size * 5:  # 最终距离检查
                # 获取原始差值文本并转换为数值
                pos_val = float(best_pos['text'].replace('+', ''))
                neg_val = float(best_neg['text'].replace('-', ''))

                # 根据单位进行换算
                if self.unit and self.unit.lower() == "um":
                    pos_val *= 1000
                    neg_val *= 1000

                result = f"+{pos_val:.3f}/-{neg_val:.3f}"
                if debug:
                    print(f"  匹配成功: {result}")
                return result
            else:
                if debug:
                    print(f"  最佳候选距离超出阈值，放弃")

        # 4. 单差值匹配（当找不到成对差值时）
        single_diffs = []
        for p in pos_diffs:
            # 确保单差值也在数值的指定侧
            if (axis == "X" and p['x'] <= x) or (axis == "Y" and p['y'] <= y):
                continue  # 不在指定侧，跳过
            dist = ((p['x'] - x) ** 2 + (p['y'] - y) ** 2) ** 0.5
            if dist < font_size * 4:
                single_diffs.append((p, dist))
                if debug:
                    print(f"单差值候选: {p['text']} 距离: {dist:.2f}")

        for n in neg_diffs:
            # 确保单差值也在数值的指定侧
            if (axis == "X" and n['x'] <= x) or (axis == "Y" and n['y'] <= y):
                continue  # 不在指定侧，跳过
            dist = ((n['x'] - x) ** 2 + (n['y'] - y) ** 2) ** 0.5
            if dist < font_size * 4:
                single_diffs.append((n, dist))
                if debug:
                    print(f"单差值候选: {n['text']} 距离: {dist:.2f}")

        if single_diffs:
            single_diffs.sort(key=lambda d: d[1])
            if debug:
                print(f"\n排序后的单差值:")
                for i, (d, dist) in enumerate(single_diffs):
                    print(f"  排序{i + 1}: {d['text']} 距离: {dist:.2f}")

            best_diff, best_dist = single_diffs[0]

            # 根据单位进行换算
            diff_val = float(best_diff['text'].replace('+', '').replace('-', ''))
            if self.unit and self.unit.lower() == "um":
                diff_val *= 1000

            sign = '+' if best_diff['text'].startswith('+') else '-'
            result = f"{sign}{diff_val:.3f}"
            if debug:
                print(f"  单差值匹配成功: {result}")
            return result

        if debug:
            print(f"  没有找到匹配的差值")
        return ""  # 完全匹配不到

    def _determine_axis(self, item):
        """轴向判断"""
        bbox = item['bbox']
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]

        # 宽高比判断
        if w / h > 1.2: return "Y"
        if h / w > 1.2: return "X"
        return "X"  # 默认X轴

    def _is_green(self, color):
        """颜色验证"""
        if color is None:
            return False
        # 将颜色转换为RGB并检查是否为目标绿色
        rgb = fitz.sRGB_to_rgb(color)
        return all(abs(c1 - c2) < 0.01 for c1, c2 in zip(rgb, self.target_color))

    def merge_green_horizontal_lines(self, pdf_path, gap_threshold=20, color_tolerance=0.01):
        """合并PDF中的绿色水平线段为连续区间"""
        doc = fitz.open(pdf_path)
        target_green = (0.0, 1.0, 0.0)  # 标准绿色（归一化后的RGB）
        horizontal_segments = []

        # 第一步：提取绿色水平线段
        for page in doc:
            for path in page.get_drawings():
                # 检查颜色是否为绿色
                path_color = path.get("color")
                if path_color is None:
                    continue
                if not all(abs(c1 - c2) < color_tolerance for c1, c2 in zip(path_color, target_green)):
                    continue

                # 处理路径中的直线项
                for item in path["items"]:
                    if item[0] == 'l':  # 直线类型
                        start = item[1]
                        end = item[2]
                        # 水平线判定（y坐标差小于0.001点）
                        if abs(start[0] - end[0]) < 1:
                            x_min = min(start[1], end[1])
                            x_max = max(start[1], end[1])
                            horizontal_segments.append((x_min, x_max))

        # 第二步：合并相邻区间
        if not horizontal_segments:
            return []

        # 按x起点排序
        sorted_segments = sorted(horizontal_segments, key=lambda y: y[0])

        # 动态合并逻辑
        merged = [list(sorted_segments[0])]
        for current_min, current_max in sorted_segments[1:]:
            last_min, last_max = merged[-1]
            if current_min <= last_max + gap_threshold:
                # 合并区间并更新最大值
                merged[-1][1] = max(last_max, current_max)
            else:
                merged.append([current_min, current_max])

        # 格式化输出
        return [(round(x_min, 2), round(x_max, 2)) for x_min, x_max in merged]

    def smart_merge_green_lines(self, pdf_path, max_attempts=10, initial_gap=20, color_tolerance=0.01):
        """动态调整间隙阈值的完整实现"""
        # 阶段1：原始合并
        stage1_result = self.merge_green_horizontal_lines(
            pdf_path=pdf_path,
            gap_threshold=initial_gap,
            color_tolerance=color_tolerance
        )
        if len(stage1_result) == 2:
            return stage1_result

        # 阶段2：动态调整gap_threshold
        current_gap = initial_gap
        if len(stage1_result) < 2:
            for attempt in range(max_attempts):
                # 生成新gap值
                new_gap = current_gap - attempt * 2
                if new_gap <= 0:
                    break
                # 使用新gap重新合并
                adjusted_result = self.merge_green_horizontal_lines(
                    pdf_path=pdf_path,
                    gap_threshold=new_gap,
                    color_tolerance=color_tolerance
                )
                # 检查是否符合要求
                if len(adjusted_result) == 2:
                    return adjusted_result
        elif len(stage1_result) > 2:
            # 生成新gap值
            for attempt in range(max_attempts):
                new_gap = current_gap + attempt * 2
                # 使用新gap重新合并
                adjusted_result = self.merge_green_horizontal_lines(
                    pdf_path=pdf_path,
                    gap_threshold=new_gap,
                    color_tolerance=color_tolerance
                )
                # 检查是否符合要求
                if len(adjusted_result) == 2:
                    return adjusted_result
        # 阶段3：绝对X轴中点分割
        page_width = self.get_page_width(pdf_path)  # 仅需要页面宽度
        split_x = page_width / 2

        return [(0, page_width), (page_width, page_width + 100)]

    def get_page_width(self, pdf_path, page_num=0):
        """获取指定页面的宽度（单位：点）"""
        doc = fitz.open(pdf_path)
        page = doc[page_num]  # 获取第一页（索引从0开始）
        width = page.rect.width
        doc.close()
        return width


# if __name__ == "__main__":
#     extractor = PrecisionLocationExtractor()
#     # 替换为你的PDF文件路径和配置文本
#     extractor.extract(r"C:\Users\86195\Documents\WXWork\1688856101597739\Cache\File\2025-07\单颗成品图纸mm(1).pdf",
#                       "测量")
#     print(extractor.model)
#     # 结果输出
#     print("{:<10} {:<8} {:<4} {:<12} {:<4}".format("数值", "差值", "轴向", "位置", "正面"))
#     print("-" * 36)
#     for item in extractor.results:
#         # 格式化数值（保留2位小数）
#         value = item["值"]
#         if isinstance(value, float):
#             value_str = f"{value:.2f}"
#         else:
#             value_str = str(value)
#         print("{:<10} {:<8} {:<4} {:<12} {:<4}".format(
#             value_str,
#             item["差"],
#             item["轴"],
#             item["位置"],
#             item["正面"]
#         ))