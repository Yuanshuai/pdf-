from pdfer import PrecisionLocationExtractor
from  excel import ExcelWriter

class Chart_conversion:
    def __init__(self, image_path,outfile_name="output.xlsx", config_text = "测量"):
        self.img_path = image_path
        self.file_name = outfile_name
        self.configText=config_text

# 使用示例
    def do(self):
        header_data1 = ['样本数', '基元属性', '位置', '正反面', 'USL', 'LSL', '', '测量值', '', '', '导入明细模板']

        writer = ExcelWriter(self.file_name)
        writer.write_header(header_data1)
        for img in self.img_path:
            extractor = PrecisionLocationExtractor()
            extractor.extract(img,self.configText)
            for p in extractor.results:
                writer.append_data([p['值'], p['差'], p['轴'], p['位置'],p['正面'],extractor.tolerance,extractor.model])
        writer.save_sorted_data()
        writer.save()

    def do1(self):
        header_data = ['单位', '测量位置', '位置', '正反面', '上限', '下限']
        writer = ExcelWriter(self.file_name)
        writer.write_header(header_data)
        for img in self.img_path:
            extractor = PrecisionLocationExtractor()
            extractor.extract(img, self.configText)
            for p in extractor.results:
                writer.append_data1(
                    [p['单位'], p['值'],p['差'], p['轴'], p['位置'], p['正面'], extractor.tolerance, extractor.model])
        writer.save_sorted_data12()
        writer.save()
    def do2(self):
        header_data = ['单位', '测量位置', '位置', '正反面', '上限', '下限']
        writer = ExcelWriter(self.file_name)
        writer.write_header(header_data)
        for img in self.img_path:
            extractor = PrecisionLocationExtractor()
            extractor.extract(img, self.configText)
            for p in extractor.results:
                writer.append_data2(
                    [p['单位'],p['值'],p['差'], p['轴'], p['位置'], p['正面'], extractor.tolerance, extractor.model])
        writer.save_sorted_data12()
        writer.save()



