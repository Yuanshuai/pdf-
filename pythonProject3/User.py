import sys
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QWidget, QPushButton, QListWidget,
                             QVBoxLayout, QHBoxLayout, QLabel, QFileDialog,
                             QListWidgetItem, QFrame, QProgressBar,QMessageBox,
                             QLineEdit, QRadioButton)
from PyQt5.QtCore import  pyqtSignal
from PyQt5.QtGui import QIcon, QFont
# 假设以下类在app.py中已实现
from app import Chart_conversion

class DarkPDFProcessor(QWidget):
    processing_started = pyqtSignal()
    processing_finished = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.init_ui()
        self.setAcceptDrops(True)
        self.set_dark_theme()

        self.processing = False
        self.output_dir = None
        self.processing_started.connect(self.show_progress)
        self.processing_finished.connect(self.hide_progress)

    def init_ui(self):
        self.setWindowTitle('自动化')
        self.setMinimumSize(800, 600)
        self.setWindowIcon(QIcon.fromTheme('document-open'))

        # 创建界面组件
        self.create_header()
        self.create_file_list()
        self.create_output_controls()
        self.create_controls()
        self.create_progress_bar()

        # 主布局
        main_layout = QVBoxLayout()
        main_layout.addWidget(self.header_frame)
        main_layout.addWidget(self.file_list)
        main_layout.addWidget(self.output_controls_frame)
        main_layout.addWidget(self.controls_frame)
        main_layout.addWidget(self.progress_bar)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        self.setLayout(main_layout)

    def create_header(self):
        self.header_frame = QFrame()
        self.header_frame.setObjectName('headerFrame')
        header_layout = QHBoxLayout()
        self.title = QLabel("PDF")
        self.title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.title.setStyleSheet("color: #e0e0e0;")
        header_layout.addWidget(self.title)
        header_layout.addStretch()
        self.header_frame.setLayout(header_layout)

    def create_output_controls(self):
        self.output_controls_frame = QFrame()
        output_layout = QVBoxLayout()
        output_layout.setSpacing(10)  # 设置布局内各控件的间距

        # 输出目录选择部分
        dir_layout = QHBoxLayout()
        self.dir_label = QLabel("输出目录：使用源文件目录")
        self.dir_label.setFont(QFont('Microsoft YaHei', 12))  # 设置字体
        self.dir_btn = QPushButton("更改目录")
        self.dir_btn.setFixedWidth(100)  # 设置按钮固定宽度
        self.dir_btn.clicked.connect(self.choose_output_dir)
        self.dir_btn.setFont(QFont('Microsoft YaHei', 10))  # 设置按钮字体
        self.dir_btn.setStyleSheet(
            "QPushButton { background-color: #4a4a4a; color: white; border: none; padding: 6px; }"
            "QPushButton:hover { background-color: #5a5a5a; }")  # 设置按钮样式

        dir_layout.addWidget(self.dir_label)
        dir_layout.addWidget(self.dir_btn)
        dir_layout.setContentsMargins(0, 0, 0, 0)  # 设置布局边距

        # 文件名模板部分
        name_layout = QHBoxLayout()
        name_label = QLabel("文件名模板：")
        name_label.setFont(QFont('Microsoft YaHei', 12))  # 设置标签字体
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("例如：analysis_{original}_report")
        self.name_input.setText("output_{original}")
        self.name_input.setFont(QFont('Microsoft YaHei', 10))  # 设置输入框字体
        self.name_input.setStyleSheet(
            "background-color: #454545; border: 1px solid #555; padding: 6px; color: #e0e0e0;")  # 设置输入框样式

        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)

        # 关键词配置部分
        config_layout = QHBoxLayout()
        config_label = QLabel("关键词：")
        config_label.setFont(QFont('Microsoft YaHei', 12))  # 设置标签字体
        self.config_input = QLineEdit()  # 创建输入框
        self.config_input.setPlaceholderText("可选参数，如：测量")  # 设置提示文本
        self.config_input.setText("测量")  # 设置默认值
        self.config_input.setFont(QFont('Microsoft YaHei', 10))  # 设置输入框字体
        self.config_input.setStyleSheet(
            "background-color: #454545; border: 1px solid #555; padding: 6px; color: #e0e0e0;")  # 设置输入框样式

        config_layout.addWidget(config_label)
        config_layout.addWidget(self.config_input)

        # 将各部分布局添加到主布局
        output_layout.addLayout(config_layout)
        output_layout.addLayout(dir_layout)
        output_layout.addLayout(name_layout)
        output_layout.setContentsMargins(10, 10, 10, 10)  # 设置布局边距

        self.output_controls_frame.setLayout(output_layout)
        self.output_controls_frame.setStyleSheet(
            "background-color: #333333; border-radius: 5px; padding: 10px;")  # 设置背景颜色和圆角样式
        self.output_controls_frame.setContentsMargins(10, 10, 10, 10)  # 设置框架边距

    def create_file_list(self):
        self.file_list = QListWidget()
        self.file_list.setObjectName('fileList')
        self.file_list.setStyleSheet("""
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #444;
                color: #e0e0e0;
            }
            QListWidget::item:hover {
                background-color: #3a3a3a;
            }
        """)

    def create_controls(self):
        self.controls_frame = QFrame()
        controls_layout = QHBoxLayout()

        self.select_btn = QPushButton("添加文件")
        self.select_btn.setIcon(QIcon.fromTheme('document-open'))
        self.select_btn.clicked.connect(self.handle_select_files)

        self.clear_btn = QPushButton("清空列表")
        self.clear_btn.setIcon(QIcon.fromTheme('edit-clear'))
        self.clear_btn.clicked.connect(self.clear_files)

        self.process_btn = QPushButton("开始转换")
        self.process_btn.setIcon(QIcon.fromTheme('system-run'))
        self.process_btn.clicked.connect(self.handle_process_files)

        # 添加模式选择按钮
        self.mode1_radio = QRadioButton("模式一")
        self.mode2_radio = QRadioButton("模式二")
        self.mode3_radio = QRadioButton("原模式")
        self.mode1_radio.setChecked(True)  # 默认选择模式一

        controls_layout.addWidget(self.select_btn)
        controls_layout.addWidget(self.clear_btn)
        controls_layout.addWidget(self.mode1_radio)
        controls_layout.addWidget(self.mode2_radio)
        controls_layout.addWidget(self.mode3_radio)
        controls_layout.addStretch()
        controls_layout.addWidget(self.process_btn)
        self.controls_frame.setLayout(controls_layout)


    def create_progress_bar(self):
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.hide()

    def set_dark_theme(self):
        style = """
        QWidget { background-color: #2d2d2d; color: #e0e0e0; }
        QPushButton { 
            background-color: #404040; 
            border: 1px solid #555; 
            padding: 6px 12px; 
            min-width: 80px;
        }
        QPushButton:hover { background-color: #505050; }
        QPushButton#processButton { 
            background-color: #0078d4; 
            color: white; 
        }
        QLineEdit { 
            background-color: #454545; 
            border: 1px solid #555; 
            padding: 6px;
        }
        QProgressBar { 
            background-color: #404040; 
            border-radius: 4px; 
            height: 12px;
        }
        QProgressBar::chunk { 
            background-color: #0078d4; 
            border-radius: 2px;
        }
        """
        self.setStyleSheet(style)

    # 核心功能方法
    def choose_output_dir(self):
        if dir_path := QFileDialog.getExistingDirectory(self, "选择输出目录"):
            self.output_dir = Path(dir_path)
            self.dir_label.setText(f"输出目录：{dir_path}")

    def handle_select_files(self):
        """选择PDF文件（修复版）"""
        files, _ = QFileDialog.getOpenFileNames(  # 使用常规赋值
            self,
            '选择PDF文件',
            '',
            'PDF文件 (*.pdf)'
        )
        if files:
            self.add_files(files)
    def add_files(self, files):
        for f in files:
            item = QListWidgetItem(f)
            item.setIcon(QIcon.fromTheme('application-pdf'))
            self.file_list.addItem(item)

    def clear_files(self):
        self.file_list.clear()
        self.progress_bar.hide()
    def handle_process_files(self):
        if self.processing: return

        file_paths = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        if not file_paths:
            QMessageBox.warning(self, "提示", "请先选择PDF文件", QMessageBox.Ok)
            return

        self.processing = True
        self.progress_bar.show()
        self.progress_bar.setRange(0, len(file_paths))
        self.process_btn.setEnabled(False)

        try:
            self.processing = True
            self.progress_bar.show()
            self.progress_bar.setRange(0, self.file_list.count())
            self.progress_bar.setValue(0)
            self.show_progress()

            # 核心修改：正确获取文件路径列表
            file_paths = self.get_file_paths()  # 新增方法获取路径

            # 生成输出路径（示例使用第一个文件的位置）
            output_path = self.generate_output_path(file_paths[0], 1)
            config_text = self.config_input.text()  # 获取输入内容[1](@ref)
            # 创建处理器并传递路径列表
            processor = Chart_conversion(file_paths, str(output_path),config_text)
            mode=self.get_mode()
            if mode==1:
                processor.do1()
            elif mode==2:
                processor.do2()
            elif mode==3:
                processor.do()

            # 更新进度
            self.progress_bar.setValue(len(file_paths))
            QMessageBox.information(self, "完成", f"处理完成 {len(file_paths)} 个文件")


        except Exception as e:
            QMessageBox.critical(self, "错误", f"处理失败：{str(e)}")


        finally:
            self.processing = False
            self.progress_bar.hide()
            self.hide_progress()
            self.file_list.clear()  # 清空文件列表

    def get_file_paths(self):
        """从QListWidget提取有效文件路径"""
        paths = []
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if item and Path(item.text()).exists():
                paths.append(item.text())
        return paths

    def generate_output_path(self, pdf_path, index):
        template = self.name_input.text().strip() or "output_{original}"
        original = Path(pdf_path).stem
        filename = template.format(original=original, index=index)

        if not filename.lower().endswith('.xlsx'):
            filename += '.xlsx'

        output_dir = self.output_dir or Path(pdf_path).parent
        output_path = output_dir / filename

        # 防重名处理
        counter = 1
        while output_path.exists():
            output_path = output_path.with_name(f"{output_path.stem}_v{counter}{output_path.suffix}")
            counter += 1

        return output_path

    # 进度控制
    def show_progress(self):
        self.progress_bar.show()
        self.process_btn.setEnabled(False)
        self.select_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)

    def hide_progress(self):
        self.progress_bar.hide()
        self.process_btn.setEnabled(True)
        self.select_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)

    # 拖拽功能
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.file_list.setStyleSheet("background-color: #3a3a3a;")

    def dragLeaveEvent(self, event):
        self.file_list.setStyleSheet("")

    def dropEvent(self, event):
        self.file_list.setStyleSheet("")
        if pdf_files := [u.toLocalFile() for u in event.mimeData().urls() if u.toLocalFile().lower().endswith('.pdf')]:
            self.add_files(pdf_files)

    def get_mode(self):
        """获取当前选择的模式"""
        if self.mode1_radio.isChecked():
            return 1
        elif  self.mode2_radio.isChecked():
            return 2
        else:
            return 3


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = DarkPDFProcessor()
    window.show()
    sys.exit(app.exec_())
