import os.path
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from tkinter import filedialog
import json
from glob import glob
from PIL import Image, ImageTk

from bboxeditor import BBoxEditor


class Annotator:
    def __init__(self, root, width, height):
        self.root_width = width
        self.root_height = height
        self.root = root
        self.root.title("Annotator")
        self.root.geometry(f"{self.root_width}x{self.root_height}")
        self.root.resizable(width=False, height=False)

        ## 定义参数
        self.img_paths = None
        self.img_anno_path = None
        self.img_anno = None
        self.labels = None
        self.current_img_ID = None
        self.current_anno_ID = None

        self._create_menu()
        self._create_layout()


    def _create_menu(self):
        menubar = tk.Menu(self.root) # 将menubar窗口
        # 文件菜单
        self.file_menu = tk.Menu(menubar, tearoff=0)
        self.file_menu.add_command(label="Open image folder", command = self.open_folder, accelerator="Ctrl+O")
        self.file_menu.add_command(label="Load bboxes", command = self.load_label, accelerator="Ctrl+L", state="disabled")
        self.file_menu.add_command(label="Load label set", command = self.load_btn_label, accelerator="Ctrl+B", state="disabled")
        self.file_menu.add_command(label="Save annotation", command = self.save_label, accelerator="Ctrl+S", state="disabled")
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Exit", command=self.exit_app)

        menubar.add_cascade(label="File", menu=self.file_menu)

        self.root.config(menu = menubar)
        self.root.bind("<Control-o>", lambda event: self.open_folder())
        self.root.bind("<Control-l>", lambda event: self.load_label())
        self.root.bind("<Control-s>", lambda event: self.save_label())
        self.root.bind("<Control-b>", lambda event: self.load_btn_label())


    def _create_layout(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self.main_frame = tk.Frame(self.root)
        self.main_frame.grid(row=0, column=0, sticky="nsew")

        self.main_frame.grid_rowconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=3)  # 左栏
        self.main_frame.grid_columnconfigure(1, weight=14)  # 中间
        self.main_frame.grid_columnconfigure(2, weight=3)  # 右栏

        self._create_left_bar()
        self._create_center_show()
        self._create_right_bar()

        self.bbeditor = BBoxEditor(self.center_frame, self.right_bottom, self.prev_anno_btn, self.next_anno_btn, self.file_listbox)


    def _create_left_bar(self):
        # 宽度占据15%， 高度填满
        # 左栏
        self.left_frame = tk.Frame(self.main_frame, bg='lightgray')
        self.left_frame.grid(row=0, column=0, sticky='nsew')


        # 配置行比例为 1:1，均分上下高度
        self.left_frame.grid_columnconfigure(0, weight=1)
        self.left_frame.grid_rowconfigure(0, weight=2)  # 占75%
        self.left_frame.grid_rowconfigure(1, weight=1)  # 占25%


        self.left_up = tk.Frame(self.left_frame, bg="lightblue")
        self.left_up.grid(row=0, column=0, sticky="nsew")
        self.left_up.grid_columnconfigure(0, weight=1)  # 使子控件可以横向拉伸
        self.left_up.grid_rowconfigure(2, weight=1)

        tk.Label(self.left_up, text="Tool", fg="#4F4F4F", bg="lightblue", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky="ew", padx=10, pady=2)
        ttk.Separator(self.left_up, orient="horizontal").grid(
            row=1, column=0, sticky="ew", padx=10, pady=(0, 5))

        # 这里可以添加工具按钮
        self.tool_container = tk.Frame(self.left_up, bg="lightblue")
        self.tool_container.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)

        self.tool_container.grid_rowconfigure(0, weight=0)
        self.tool_container.grid_rowconfigure(1, weight=0)
        self.tool_container.grid_columnconfigure(0, weight=1)
        self.tool_container.grid_propagate(False)

        self.draw_bbox_btn = tk.Button(
            self.tool_container,
            text="Supplementary BBox",
            bg = "#8c8c8c",
            relief = "flat",
            command=self.on_supplementary_bbox
        )
        self.draw_bbox_btn.grid(row=0, column=0, sticky = "ew", pady = 5)
        self.draw_bbox_btn.config(state="disabled")

        self.anno_label_btn = tk.Button(
            self.tool_container,
            text = "Annotate Label",
            bg = "#8c8c8c",
            relief = "flat",
            command = self.on_annotate_label
        )
        self.anno_label_btn.grid(row=1, column=0, sticky = "ew", pady = 5)
        self.anno_label_btn.config(state="disabled")



        self.left_bottom = tk.Frame(self.left_frame, bg="pink")
        self.left_bottom.grid(row=1, column=0, sticky="nsew")

        self.left_bottom.grid_columnconfigure(0, weight=1)
        self.left_bottom.grid_rowconfigure(0, weight=0)  # 标题行固定高度
        self.left_bottom.grid_rowconfigure(1, weight=0)  # 分隔符固定高度
        self.left_bottom.grid_rowconfigure(2, weight=1)  # 列表框占据

        tk.Label(self.left_bottom, text="Image List", fg="#4F4F4F", bg="pink", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky="ew", padx=10, pady=2)
        ttk.Separator(self.left_bottom, orient="horizontal").grid(
            row=1, column=0, sticky="ew", padx=10, pady=(0, 5))

        self.file_listbox = tk.Listbox(self.left_bottom)
        self.file_listbox.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
        self.file_listbox.bind("<<ListboxSelect>>", self.on_image_select)

    def _create_center_show(self):
        # 宽度占据70%， 高度填满
        # 中间
        self.center_frame = tk.Frame(self.main_frame, bg='white')
        self.center_frame.grid(row=0, column=1, sticky='nsew')

        # 将 center_frame 分为两行，上面 85%，下面 15%
        self.center_frame.grid_rowconfigure(0, weight=90)
        self.center_frame.grid_rowconfigure(1, weight=2)
        self.center_frame.grid_columnconfigure(0, weight=1)

        # 上方 Canvas 区域
        # self.canvas = tk.Canvas(self.center_frame, bg='black')
        # self.canvas.grid(row=0, column=0, sticky="nsew")

        # 下方按钮区域
        self.canvas_buttons_frame = tk.Frame(self.center_frame, bg="white")
        self.canvas_buttons_frame.grid(row=1, column=0, sticky="nsew")

        for i in range(4):
            self.canvas_buttons_frame.grid_columnconfigure(i, weight=1)
        # 按钮
        self.prev_img_btn = tk.Button(self.canvas_buttons_frame, text="prev img",command=self.on_prev_img_btn)
        self.prev_img_btn.grid(row=0, column=0, sticky="ew", padx=5, pady=5)
        self.prev_img_btn.config(state="disabled")

        self.next_img_btn = tk.Button(self.canvas_buttons_frame, text="next img",command=self.on_next_img_btn)
        self.next_img_btn.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        self.next_img_btn.config(state="disabled")

        self.prev_anno_btn = tk.Button(self.canvas_buttons_frame, text = "prev anno",command=self.on_prev_anno_btn)
        self.prev_anno_btn.grid(row=0, column=2, sticky="ew", padx=5, pady=5)
        self.prev_anno_btn.config(state="disabled")

        self.next_anno_btn = tk.Button(self.canvas_buttons_frame, text = "next anno",command=self.on_next_anno_btn)
        self.next_anno_btn.grid(row=0, column=3, sticky="ew", padx=5, pady=5)
        self.next_anno_btn.config(state="disabled")

    def _create_right_bar(self):
        # 右栏
        self.right_frame = tk.Frame(self.main_frame, bg='lightgray')
        self.right_frame.grid(row=0, column=2, sticky='nsew')

        # 配置行比例为 1:1，均分上下高度
        self.right_frame.grid_rowconfigure(0, weight=2)
        self.right_frame.grid_rowconfigure(1, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        # 右上部分 - Annotation
        self.right_up = tk.Frame(self.right_frame, bg="lightblue")
        self.right_up.grid(row=0, column=0, sticky="nsew")
        self.right_up.grid_columnconfigure(0, weight=1)
        self.right_up.grid_rowconfigure(0, weight=0)  # 标题行固定高度
        self.right_up.grid_rowconfigure(1, weight=0)  # 分隔符固定高度
        self.right_up.grid_rowconfigure(2, weight=1)  # 内容区域占据剩余空间

        tk.Label(self.right_up, text="Annotation", fg="#4F4F4F", bg="lightblue", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky="ew", padx=10, pady=2)
        ttk.Separator(self.right_up, orient="horizontal").grid(
            row=1, column=0, sticky="ew", padx=10, pady=(0, 5))

        # # 这里可以添加标注工具控件
        # self.annotation_container = tk.Frame(self.right_up, bg="lightblue")
        # self.annotation_container.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)

        # 右下部分 - Bbox List
        self.right_bottom = tk.Frame(self.right_frame, bg="pink")
        self.right_bottom.grid(row=1, column=0, sticky="nsew")
        self.right_bottom.grid_columnconfigure(0, weight=1)
        self.right_bottom.grid_rowconfigure(0, weight=0)  # 标题行固定高度
        self.right_bottom.grid_rowconfigure(1, weight=0)  # 分隔符固定高度
        self.right_bottom.grid_rowconfigure(2, weight=1)  # 内容区域占据剩余空间

        tk.Label(self.right_bottom, text="Bbox List", fg="#4F4F4F", bg="pink", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky="ew", padx=10, pady=2)
        ttk.Separator(self.right_bottom, orient="horizontal").grid(
            row=1, column=0, sticky="ew", padx=10, pady=(0, 5))

        # 这里可以添加边界框列表
        # self.bbox_listbox = tk.Listbox(self.right_bottom)
        # self.bbox_listbox.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)

    ##### 回调函数: 系统操作对应的回调函数
    def open_folder(self):
        if self.img_anno != None:
            self.save_label()

        folder_path = filedialog.askdirectory()
        self.img_paths = glob(f"{folder_path}/*.jpg")

        if not self.img_paths:
            messagebox.showinfo("No Images","No .jpg images found in the selected folder.")

        self.file_listbox.delete(0, tk.END)
        for path in self.img_paths:
            filename = os.path.basename(path)
            self.file_listbox.insert(tk.END, f"{filename} | [{0}/{'null'}]")

        self.current_img_ID = 0
        self.bbeditor.current_imgIndex = self.current_img_ID
        self.show_image(index=self.current_img_ID)

        if self.img_anno_path != None:
            self.bbeditor.clean_all_annotation(self.img_anno_path)
            self.img_anno_path = None
            self.img_anno = None

        self.prev_img_btn.config(state="disabled")
        self.next_img_btn.config(state="disabled")
        self.prev_anno_btn.config(state="disabled")
        self.next_anno_btn.config(state="disabled")

        self.file_menu.entryconfig("Load bboxes", state="normal")

    def load_label(self):
        if self.img_anno != None:
            self.save_label()

        file_path = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[("JSON 文件", "bboxes_*.json"), ("所有文件", "*.*")]
        )
        self.img_anno_path = file_path
        with open(self.img_anno_path, "r") as fp:
            self.img_anno = json.loads(fp.read())


        for i, path in enumerate(self.img_paths):
            filename = os.path.basename(path)
            imgID = path.split("\\")[-1].split(".")[0]

            total = len(self.img_anno[imgID])
            not_null = 0
            for k,v in self.img_anno[imgID].items():
                if v["label"] != None:
                    not_null += 1

            self.file_listbox.delete(i)
            self.file_listbox.insert(i, f"{filename} | [{not_null}/{total}]")

        self.bbeditor.set_all_annotation(img_annotation=self.img_anno) #设置一个图集中所有的bbox内容

        imgID = self.get_imgID()
        self.bbeditor.set_annotation(img_ID=imgID)
        self.bbeditor.current_imgID = imgID
        self.current_anno_ID = 0
        self.bbeditor.current_anno_ID = self.current_anno_ID


        # self.bbeditor.load_single_bbox(imgID, self.current_anno_ID)
        self.bbeditor.load_all_bboxes()
        self.bbeditor.supplementary_state = True

        self.next_img_btn.config(state="normal")
        self.prev_anno_btn.config(state="disabled")
        self.next_anno_btn.config(state="disabled")

        self.draw_bbox_btn.config(state="normal")
        self.anno_label_btn.config(state="normal")

        self.file_menu.entryconfig("Load label set", state="normal")
        self.file_menu.entryconfig("Save annotation", state="normal")

    def load_btn_label(self):
        file_path = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[("JSON 文件", "labels_*.json"), ("所有文件", "*.*")]
        )
        with open(file_path, "r") as fp:
            self.labels = json.loads(fp.read())

        # 这里可以添加标注工具控件
        self.annotation_container = tk.Frame(self.right_up, bg="lightblue")
        self.annotation_container.grid(row=2, column=0, sticky="nsew", padx=5)
        for i in range(len(self.labels)):
            self.annotation_container.grid_rowconfigure(i, weight=0)
        self.annotation_container.grid_columnconfigure(0, weight=1)
        self.annotation_container.grid_propagate(False)
        self.label_btns = []
        for i, (label, tag) in enumerate(self.labels.items()):
            btn = tk.Button(
                self.annotation_container,
                text=label,
                bg="#8c8c8c",  # 背景色
                relief="flat",  # 无边框
                command=lambda l=label, t=tag: self.on_label_btn(l,t)
            )
            self.label_btns.append(btn)
            if i != len(self.labels):
                btn.grid(row=i,column=0, sticky = "ew",  pady = 5)

        for btn in self.label_btns:
            btn.config(state = "disabled")

    def save_label(self):
        print(self.img_anno_path)
        self.bbeditor.save_all_annotation(self.img_anno_path)

    def exit_app(self):
        if self.img_anno != None:
            self.save_label()
        self.root.destroy()

    ##### 回调函数: 界面操作对应的回调函数
    def on_label_btn(self, label, tag):
        print(f"按钮被点击：标签为 {label}, 代码为：{tag}")
        self.bbeditor.set_anno_label(label=label, tag=tag)

    def on_prev_img_btn(self):
        if self.current_img_ID - 1 == 0:
            self.prev_img_btn.config(state = "disabled")
        self.next_img_btn.config(state = "normal")

        self.current_img_ID -= 1
        self.bbeditor.current_imgIndex = self.current_img_ID
        self.show_image(self.current_img_ID)

        imgID = self.get_imgID()
        self.bbeditor.current_imgID = imgID
        self.bbeditor.load_all_bboxes()
        self.bbeditor.supplementary_state = True

        self.file_listbox.selection_clear(0,tk.END)
        self.file_listbox.selection_set(self.current_img_ID)
        self.file_listbox.activate(self.current_img_ID)
        self.file_listbox.see(self.current_img_ID)

        if self.img_anno != None:
            imgID = self.get_imgID()
            self.bbeditor.set_annotation(img_ID=imgID)
            self.current_anno_ID = 0
            self.bbeditor.current_anno_ID = self.current_anno_ID
            # self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.current_anno_ID)


            self.prev_anno_btn.config(state="disabled")
            self.next_anno_btn.config(state="normal")



    def on_next_img_btn(self):
        if self.current_img_ID + 1 == len(self.img_paths) - 1:
            self.next_img_btn.config(state="disabled")
        self.prev_img_btn.config(state="normal")

        self.current_img_ID += 1
        self.bbeditor.current_imgIndex = self.current_img_ID
        self.show_image(self.current_img_ID)

        imgID = self.get_imgID()
        self.bbeditor.current_imgID = imgID
        self.bbeditor.load_all_bboxes()
        self.bbeditor.supplementary_state = True

        self.file_listbox.selection_clear(0, tk.END)
        self.file_listbox.selection_set(self.current_img_ID)
        self.file_listbox.activate(self.current_img_ID)
        self.file_listbox.see(self.current_img_ID)

        if self.img_anno != None:
            imgID = self.get_imgID()
            self.bbeditor.set_annotation(img_ID=imgID)
            self.current_anno_ID = 0
            self.bbeditor.current_anno_ID = self.current_anno_ID
            # self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.current_anno_ID)

            self.prev_anno_btn.config(state="disabled")
            self.next_anno_btn.config(state="normal")




    def on_prev_anno_btn(self):

        if self.bbeditor.current_anno_ID != None:
            self.current_anno_ID = self.bbeditor.current_anno_ID

        if self.current_anno_ID - 1 == 0:
            self.prev_anno_btn.config(state = "disabled")
        self.next_anno_btn.config(state = "normal")

        print(self.current_anno_ID)

        self.current_anno_ID -= 1
        self.bbeditor.current_anno_ID = self.current_anno_ID


        # self.bbox_listbox.selection_clear(0,tk.END)
        # self.bbox_listbox.selection_set(self.current_anno_ID)
        # self.bbox_listbox.activate(self.current_anno_ID)
        # self.bbox_listbox.see(self.current_anno_ID)

        imgID = self.get_imgID()
        self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.current_anno_ID)


    def on_next_anno_btn(self):
        if self.bbeditor.current_anno_ID != None:
            self.current_anno_ID = self.bbeditor.current_anno_ID

        imgID = self.get_imgID()
        if self.current_anno_ID + 1 == len(self.img_anno[imgID]) - 1:
            self.next_anno_btn.config(state="disabled")
        self.prev_anno_btn.config(state="normal")

        self.current_anno_ID += 1
        self.bbeditor.current_anno_ID = self.current_anno_ID
        # self.bbox_listbox.selection_clear(0, tk.END)
        # self.bbox_listbox.selection_set(self.current_anno_ID)
        # self.bbox_listbox.activate(self.current_anno_ID)
        # self.bbox_listbox.see(self.current_anno_ID)

        imgID = self.get_imgID()
        self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.current_anno_ID)


    def on_image_select(self, event):
        selection = event.widget.curselection()
        if selection:
            index = selection[0]
            self.current_img_ID = index
            self.bbeditor.current_imgIndex = self.current_img_ID
            self.show_image(self.current_img_ID)

            imgID = self.get_imgID()
            self.bbeditor.current_imgID = imgID

            self.bbeditor.load_all_bboxes()
            self.bbeditor.supplementary_state = True

            if self.current_img_ID == 0:
                self.next_img_btn.config(state="normal")
                self.prev_img_btn.config(state="disabled")
            elif self.current_img_ID == len(self.img_paths) -1:
                self.next_img_btn.config(state="disabled")
                self.prev_img_btn.config(state="normal")
            else:
                self.prev_img_btn.config(state="normal")
                self.next_img_btn.config(state="normal")

            if self.img_anno != None:

                imgID = self.get_imgID()
                self.bbeditor.set_annotation(img_ID=imgID)
                self.current_anno_ID = 0
                self.bbeditor.current_anno_ID = self.current_anno_ID
                # self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.current_anno_ID)

                self.prev_anno_btn.config(state="disabled")
                self.next_anno_btn.config(state="normal")

    def on_supplementary_bbox(self):
        self.bbeditor.load_all_bboxes()
        self.bbeditor.supplementary_state = True

        for btn in self.label_btns:
            btn.config(state = "disabled")

        self.prev_anno_btn.config(state="disabled")
        self.next_anno_btn.config(state="disabled")


    def on_annotate_label(self):
        imgID = self.get_imgID()
        print(self.current_anno_ID)
        print(self.bbeditor.current_anno_ID)
        self.bbeditor.load_single_bbox(img_ID=imgID, anno_ID=self.bbeditor.current_anno_ID)
        self.bbeditor.supplementary_state = False

        for btn in self.label_btns:
            btn.config(state = "normal")


    def show_image(self, index):
        img_path = self.img_paths[index]
        self.bbeditor.set_image(image_path=img_path)

        # origin_img = Image.open(img_path)
        #
        # # 获取 Canvas 实际大小
        # canvas_width = self.canvas.winfo_width()
        # canvas_height = self.canvas.winfo_height()
        #
        # if canvas_width == 1 and canvas_height == 1:
        #     # Canvas 还未真正渲染，延迟调用
        #     self.canvas.after(100, lambda: self.show_image(index))
        #     return
        #
        # # 原图大小
        # img_width, img_height = origin_img.size
        #
        # # 计算缩放比例，确保图片完全显示在 canvas 中
        # scale = min(canvas_width / img_width, canvas_height / img_height)
        #
        # new_width = int(img_width * scale)
        # new_height = int(img_height * scale)
        #
        # resized_img = origin_img.resize((new_width, new_height))
        # self.tk_img = ImageTk.PhotoImage(resized_img)
        #
        # self.canvas.delete("all")
        # x = canvas_width // 2
        # y = canvas_height // 2
        # self.canvas.create_image(x, y, anchor="center", image=self.tk_img)

    def get_imgID(self):
        curr_img_path = self.img_paths[self.current_img_ID]
        return curr_img_path.split("\\")[-1].split(".")[0]


def main():
    root = tk.Tk();
    app = Annotator(root, width=1080, height=720)
    root.mainloop()

if __name__ == "__main__":
    main()