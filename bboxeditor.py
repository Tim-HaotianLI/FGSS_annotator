import tkinter as tk
from PIL import Image, ImageTk

import json

from sympy.geometry.entity import scale

DRAG_THRESHOLD = 5
HANDLE_SIZE = 6  # 控制点半径


class BBoxEditor:
    def __init__(self, img_root, bboxList_root, prev_anno_btn, next_anno_btn, file_listbox):
        self.canvas = tk.Canvas(img_root, bg="white")
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Delete>", self.on_delete)
        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Leave>", self.on_mouse_leave)
        self.canvas.focus_set()

        self.crosshair_v = self.canvas.create_line(0, 0, 0, 0, fill="green", width=2, dash=(2, 2))
        self.crosshair_h = self.canvas.create_line(0, 0, 0, 0, fill="green", width=2, dash=(2, 2))

        self.bbox_listbox = tk.Listbox(bboxList_root)
        self.bbox_listbox.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)

        self.prev_anno_btn = prev_anno_btn
        self.next_anno_btn = next_anno_btn

        self.img_annotation = None  # 一个数据集中所有的annotation

        self.rects = [] # 存储bbox [一般是一张图]
        self.handles = [] # 存储控制的bbox的四个节点集

        self.current_rect = None
        self.start_x = self.start_y = 0
        self.offset_x = self.offset_y = 0

        self.drawing = False

        self.selected_rect = None
        self.dragging_rect = False
        self.hover_rect = None
        self.last_selected_rect = None  # 用于记录被取消选中的 bbox

        self.dragging_handle = None

        self.img_x, self.img_y = None, None

        self.supplementary_state = False
        self.current_imgID = None
        self.current_imgIndex = None
        self.current_anno_ID = None
        self.bbox_list = []
        self.prev_anno_btn = prev_anno_btn
        self.next_anno_btn = next_anno_btn
        self.file_listbox = file_listbox


    def set_image(self, image_path):
        origin_img = Image.open(image_path)

        # 获取 Canvas的实际大小
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        if canvas_width == 1 and canvas_height == 1:
            # Canvas没有真正的渲染，延迟调用
            self.canvas.after(100, lambda: self.set_image(image_path))

        # 原图大小
        img_width, img_height = origin_img.size

        # 计算缩放比例，确保图片完全显示在 canvas 中
        self.scale = min(canvas_width / img_width, canvas_height / img_height)

        # print(f"canvas_width:{canvas_width}, canvas_height:{canvas_height}, img_width:{img_width}, img_height:{img_height}, scale:{self.scale}")

        self.img_w = int(img_width * self.scale)
        self.img_h = int(img_height * self.scale)

        resized_img = origin_img.resize((self.img_w, self.img_h))
        self.tk_img = ImageTk.PhotoImage(resized_img)

        self.canvas.delete("all")
        x = canvas_width // 2
        y = canvas_height // 2
        self.canvas.create_image(x, y, anchor="center", image=self.tk_img)

        self.img_x = x - self.img_w//2
        self.img_y = y - self.img_h//2

    def process_bbox(self, img_ID):
        pass

    def set_all_annotation(self, img_annotation): # 拿到所有images的annotation
        self.img_annotation = img_annotation

    def clean_all_annotation(self, bbox_path): # 换了个folder, 需要将所有的内容先保存下来
        with open(bbox_path,"w") as fp:
            fp.write(json.dumps(self.img_annotation))
        self.img_annotation = None
        self.rects.clear()

    def save_all_annotation(self, bbox_path): # 换了个folder, 需要将所有的内容先保存下来
        with open(bbox_path,"w") as fp:
            fp.write(json.dumps(self.img_annotation))
        # self.img_annotation = None
        # self.rects.clear()

    def original_to_scaled(self, bbox):
        x1 = bbox[0]
        y1 = bbox[1]
        x2 = bbox[2]
        y2 = bbox[3]

        return [int(x1 * self.scale+self.img_x),
                int(y1 * self.scale+self.img_y),
                int(x2 * self.scale+self.img_x),
                int(y2 * self.scale+self.img_y)
                ]

    def scaled_to_original(self, bbox):
        x1 = bbox[0]
        y1 = bbox[1]
        x2 = bbox[2]
        y2 = bbox[3]

        return [int((x1 - self.img_x)/ self.scale),
                int((y1 - self.img_y) / self.scale),
                int((x2 - self.img_x) / self.scale),
                int((y2 - self.img_y)  / self.scale)
                ]


    def set_annotation(self, img_ID): # 设置一张图片在bbox_listbox上展示的内容
        # self.rects.clear()
        self.bbox_listbox.delete(0, tk.END)

        # print("img_annotation:", self.img_annotation)

        for tag, anno in self.img_annotation[img_ID].items():
            self.bbox_listbox.insert(tk.END, f"{anno['label']} | {[int(x) for x in anno['bbox']]}")

        self.bbox_listbox.bind("<<ListboxSelect>>", self.on_anno_select)
        self.current_imgID = img_ID

        self.prev_anno_btn.config(state="disabled")
        self.next_anno_btn.config(state="normal")


    def on_anno_select(self,event):
        selection = event.widget.curselection()
        if selection:
            index = selection[0]
            self.current_anno_ID = index
            self.load_single_bbox(self.current_imgID, self.current_anno_ID)

        if self.current_anno_ID == 0:
            self.prev_anno_btn.config(state="disabled")
            self.next_anno_btn.config(state="normal")
        elif self.current_anno_ID == len(self.img_annotation[self.current_imgID]) - 1:
            self.prev_anno_btn.config(state="normal")
            self.next_anno_btn.config(state="disabled")
        else:
            self.prev_anno_btn.config(state="normal")
            self.next_anno_btn.config(state="normal")


    def load_single_bbox(self, img_ID, anno_ID): # 设置展示一个bbox
        # print(self.rects)
        if len(self.rects) != 0:
            for i,rect in enumerate(self.rects):
                if i == anno_ID:
                    self.canvas.itemconfig(rect, state="normal")
                else:
                    self.canvas.itemconfig(rect, state="hidden")
            # self.rects.clear()

        # coord = self.canvas.coords(self.rects[anno_ID])
        #
        # bbox = self.img_annotation[img_ID][str(anno_ID)]["bbox"]
        # rect_id = self.canvas.create_rectangle(*bbox, outline="blue", width = 3)
        # self.rects.append(rect_id)

        self.bbox_listbox.selection_clear(0,tk.END)
        self.bbox_listbox.selection_set(anno_ID)
        self.bbox_listbox.activate(anno_ID)
        self.bbox_listbox.see(anno_ID)

        if anno_ID == 0:
            self.prev_anno_btn.config(state="disabled")
            self.next_anno_btn.config(state="normal")
        elif anno_ID == len(self.img_annotation[self.current_imgID]) - 1:
            self.prev_anno_btn.config(state="normal")
            self.next_anno_btn.config(state="disabled")
        else:
            self.prev_anno_btn.config(state="normal")
            self.next_anno_btn.config(state="normal")
        self.bbox_listbox.bind("<<ListboxSelect>>", self.on_anno_select)


    def set_anno_label(self, label, tag):
        self.img_annotation[self.current_imgID][str(self.current_anno_ID)]["label"] = label
        # print(self.img_annotation[self.current_imgID])

        self.bbox_listbox.delete(self.current_anno_ID)
        self.bbox_listbox.insert(
            self.current_anno_ID,
            f"{self.img_annotation[self.current_imgID][str(self.current_anno_ID)]['label']} | {[ int(x) for x in self.img_annotation[self.current_imgID][str(self.current_anno_ID)]['bbox']]}"
        )
        self.update_file_bboxlist()

    def update_file_bboxlist(self):
        total = len(self.img_annotation[self.current_imgID])
        not_null = 0
        for k, v in self.img_annotation[self.current_imgID].items():
            if v["label"] != None:
                not_null += 1

        self.file_listbox.delete(self.current_imgIndex)
        self.file_listbox.insert(
            self.current_imgIndex,
            f"{self.current_imgID}.jpg | [{not_null}/{total}]"
        )

        # print(f"{self.current_imgID}--[{not_null}:{total}]")

    def load_all_bboxes(self):
        """根据已有坐标绘制初始 bbox 并添加到交互系统"""
        if len(self.rects) != 0:
            for rect in self.rects:
                self.canvas.delete(rect)
            self.rects.clear()

        for k, anno in self.img_annotation[self.current_imgID].items():
            scaled_bbox = self.original_to_scaled(anno["bbox"])
            rect_id = self.canvas.create_rectangle(*scaled_bbox,outline="blue",width=3)
            self.rects.append(rect_id)

        self.previous_rects_num = len(self.rects)
        # print(self.rects)

        self.prev_anno_btn.config(state = "disabled")
        self.next_anno_btn.config(state = "disabled")
        self.bbox_listbox.bind("<<ListboxSelect>>", self.on_anno_disable_select)

        # self.bbox_listbox.bind("<<ListboxSelect>>", self.on_anno_select)
    def on_anno_disable_select(self,event):
        self.bbox_listbox.selection_clear(0, tk.END)
        return "break"

    def is_within_image(self, x, y):
        if self.img_x == None and self.img_y == None:
            return
        return self.img_x <= x <= self.img_x + self.img_w and self.img_y <= y <= self.img_y+ self.img_h

    def on_mouse_move(self,event):
        if not self.is_within_image(event.x, event.y):
            self.on_mouse_leave(event)
            return

        # canvas_width = self.canvas.winfo_width()
        # canvas_height = self.canvas.winfo_height()
        #
        # self.canvas.coords(self.crosshair_v, event.x, 0, event.x, canvas_height)
        # self.canvas.coords(self.crosshair_h, 0, event.y, canvas_width, event.y)
        self.update_crosshair(event.x, event.y)

        if self.selected_rect:
            return # 正在选中状态的时候，不hover其他

        tolerance = 8
        items = self.canvas.find_overlapping(event.x - tolerance, event.y -tolerance, event.x + tolerance, event.y + tolerance)

        new_hover = None
        for item in items:
            if item in self.rects:
                new_hover = item
                break

        if new_hover != self.hover_rect:
            if self.hover_rect and self.hover_rect != self.selected_rect:
                self.canvas.itemconfig(self.hover_rect, dash = (), width = 3)

            if new_hover and new_hover != self.selected_rect:
                self.canvas.itemconfig(new_hover, dash = (4,2), width = 4)

            self.hover_rect = new_hover

    def update_crosshair(self, x, y):
        x = max(self.img_x, min(x, self.img_x + self.img_w))
        y = max(self.img_y, min(y, self.img_y + self.img_h))
        self.canvas.coords(self.crosshair_v, x, self.img_y, x, self.img_y + self.img_h)
        self.canvas.coords(self.crosshair_h, self.img_x, y, self.img_x + self.img_w, y)
        # w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        # self.canvas.coords(self.crosshair_v, x, 0, x, h)
        # self.canvas.coords(self.crosshair_h, 0, y, w, y)

    def on_mouse_leave(self,event):
        self.canvas.coords(self.crosshair_v, 0, 0, 0, 0)
        self.canvas.coords(self.crosshair_h, 0, 0, 0, 0)


    def on_click(self, event):
        self.canvas.focus_set()
        if not self.is_within_image(event.x, event.y):
            self.deselect_all()
            return

        self.start_x, self.start_y = event.x, event.y
        self.drawing = False
        self.dragging_handle = None
        self.dragging_rect = False

        # 优先检测控制点
        for i, handle in enumerate(self.handles):
            x1, y1, x2, y2 = self.canvas.coords(handle)
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.dragging_handle = i
                return

        # 检查是否点中矩形
        tolerance = 8
        items = self.canvas.find_overlapping(
            event.x - tolerance,
            event.y - tolerance,
            event.x + tolerance,
            event.y + tolerance
        )
        for item in items:
            if item in self.rects:
                self.select_rect(item)
                self.dragging_rect = True
                x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
                self.offset_x = event.x - x1
                self.offset_y = event.y - y1
                return
        self.deselect_all()

    def on_drag(self, event):

        if not self.is_within_image(event.x, event.y):
            return

        self.update_crosshair(event.x, event.y)
        if self.dragging_handle is not None and self.selected_rect:
            x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
            # 固定对角，拖动当前角
            handle_index = self.dragging_handle
            corners = [
                [x1, y1], [x2, y1], [x2, y2], [x1, y2]
            ]
            opposite_index = (handle_index + 2) % 4
            fixed_corner = corners[opposite_index]
            new_corner = [event.x, event.y]

            new_x1 = min(fixed_corner[0], new_corner[0])
            new_y1 = min(fixed_corner[1], new_corner[1])
            new_x2 = max(fixed_corner[0], new_corner[0])
            new_y2 = max(fixed_corner[1], new_corner[1])

            self.canvas.coords(self.selected_rect, new_x1, new_y1, new_x2, new_y2)
            self.update_handles()
            return

        if self.dragging_rect and self.selected_rect:
            x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
            dx = event.x - x1 - self.offset_x
            dy = event.y - y1 - self.offset_y
            self.canvas.move(self.selected_rect, dx, dy)
            for handle in self.handles:
                self.canvas.move(handle, dx, dy)
            return

        dx = abs(event.x - self.start_x)
        dy = abs(event.y - self.start_y)

        if not self.drawing and (dx > DRAG_THRESHOLD or dy > DRAG_THRESHOLD):
            self.drawing = True
            self.current_rect = self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline="blue", width=3
            )
            self.rects.append(self.current_rect)
            # print(self.rects)

        elif self.drawing and self.current_rect:
            self.canvas.coords(self.current_rect, self.start_x, self.start_y, event.x, event.y)

    def on_release(self, event):
        if not self.is_within_image(event.x, event.y):
            return

        if self.drawing and self.current_rect:
            self.select_rect(self.current_rect)
            # ---新增：新建bbox时，例可写入annotation&bbox_list
            coords = self.canvas.coords(self.current_rect)
            rectIndex = self.rects.index(self.current_rect)
            original_coords = self.scaled_to_original(coords)
            # 写入annotation
            self.img_annotation[self.current_imgID][str(rectIndex)] = {
                "label":None,
                "bbox":original_coords
            }

            self.bbox_listbox.insert(rectIndex,f"None | {[int(x) for x in original_coords]}")
            self.current_anno_ID = rectIndex
        else:
            if self.selected_rect is not None and self.current_anno_ID is not None:
                coords = self.canvas.coords(self.selected_rect)
                original_coords = self.scaled_to_original(coords)
                self.img_annotation[self.current_imgID][str(self.current_anno_ID)]["bbox"] = original_coords

                self.bbox_listbox.delete(self.current_anno_ID)
                self.bbox_listbox.insert(
                    self.current_anno_ID,
                    f"{self.img_annotation[self.current_imgID][str(self.current_anno_ID)]['label']} | {[int(x) for x in original_coords]}"
                )




        self.current_rect = None
        self.drawing = False
        self.dragging_handle = None
        self.dragging_rect = False

    def on_delete(self, event):
        # print("On Delete(failing):  ----  ", self.selected_rect)
        if self.selected_rect:
            # print("On Delete:  ----  ",self.selected_rect)
            rectIndex = self.rects.index(self.selected_rect)
            count = 0
            new_items = {}
            for k, v in self.img_annotation[self.current_imgID].items():
                if k == str(rectIndex):
                    print(k, rectIndex, type(k), type(rectIndex))
                    continue
                new_items[str(count)] = v
                count += 1
            self.img_annotation[self.current_imgID] = new_items
            self.update_file_bboxlist()
            # print("on_delete:  ", self.img_annotation[self.current_imgID])
            # print("on_delete:  ", self.rects)

            self.bbox_listbox.delete(rectIndex)


            self.canvas.delete(self.selected_rect)
            self.rects.remove(self.selected_rect)
            for h in self.handles:
                self.canvas.delete(h)
            self.handles = []
            self.selected_rect = None

    def select_rect(self, rect_id):

        # x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
        # print(x1, y1, x2, y2)

        self.deselect_all()
        self.selected_rect = rect_id
        self.last_selected_rect = rect_id  # 记录当前选中项
        self.canvas.itemconfig(rect_id, outline="red", width=3)
        rectIndex = self.rects.index(rect_id)
        self.current_anno_ID = rectIndex
        # print("select_rect func: ",self.rects)
        # print("select_rect func: ",rect_id)
        # print("select_rect func: ",self.img_annotation[self.current_imgID])

        self.draw_handles()

    def deselect_all(self):

        if self.selected_rect and self.last_selected_rect == self.selected_rect:
            # 打印被取消选中 bbox 的 ID 和坐标


            if self.supplementary_state == True:
                if len(self.rects) != self.previous_rects_num:
                    for i,rect in enumerate(self.rects):
                        coords = self.canvas.coords(rect)
                        original_coords = self.scaled_to_original(coords)
                        if self.img_annotation[self.current_imgID].get(str(i)):
                            self.img_annotation[self.current_imgID][str(i)] = {
                                "label":self.img_annotation[self.current_imgID][str(i)]["label"],
                                "bbox": original_coords
                            }
                        else:
                            self.img_annotation[self.current_imgID][str(i)] = {
                                "label": None,
                                "bbox": original_coords
                            }

                    self.bbox_listbox.delete(0,tk.END)
                    for i, (k, anno) in enumerate(self.img_annotation[self.current_imgID].items()):
                        self.bbox_listbox.insert(
                            i,
                            f"{anno['label']} | {[int(x) for x in anno['bbox']]}"
                        )
                    self.previous_rects_num = len(self.rects)
                else:
                    pass
            elif self.supplementary_state == False:
                coords = self.canvas.coords(self.selected_rect)
                self.img_annotation[self.current_imgID][str(self.current_anno_ID)]["bbox"] = coords

                # print(self.img_annotation[self.current_imgID])
                # print(self.current_anno_ID)
                self.bbox_listbox.delete(self.current_anno_ID)
                self.bbox_listbox.insert(
                    self.current_anno_ID,
                    f"{self.img_annotation[self.current_imgID][str(self.current_anno_ID)]['label']} | {self.img_annotation[self.current_imgID][str(self.current_anno_ID)]['bbox']}"
                )

                # print(self.rects)

        for rect in self.rects:
            self.canvas.itemconfig(rect, outline="blue", width=3)

        for h in self.handles:
            self.canvas.delete(h)
        self.handles = []

        if self.hover_rect:
            self.canvas.itemconfig(self.hover_rect, dash = (), width = 3)
            self.hover_rect = None


        self.selected_rect = None

    def draw_handles(self):
        self.handles = []
        x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
        points = [
            (x1, y1), (x2, y1), (x2, y2), (x1, y2)
        ]
        for x, y in points:
            handle = self.canvas.create_oval(
                x - HANDLE_SIZE, y - HANDLE_SIZE,
                x + HANDLE_SIZE, y + HANDLE_SIZE,
                fill="white", outline="black"
            )
            self.handles.append(handle)

    def update_handles(self):
        x1, y1, x2, y2 = self.canvas.coords(self.selected_rect)
        points = [
            (x1, y1), (x2, y1), (x2, y2), (x1, y2)
        ]
        for i, (x, y) in enumerate(points):
            self.canvas.coords(
                self.handles[i],
                x - HANDLE_SIZE, y - HANDLE_SIZE,
                x + HANDLE_SIZE, y + HANDLE_SIZE
            )
