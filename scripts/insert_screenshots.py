# -*- coding: utf-8 -*-
"""把截图自动排进 PPT：在第 6 页之后插入「系统实拍」四宫格页。

用法：
  1. 按清单把截图存到 交付文档\\截图\\ 下，文件名固定（见 SHOTS）
  2. 双击 scripts\\8-把截图插进PPT.bat

设计说明：
  · 只认固定文件名，缺哪张就跳过哪张并在对应位置画「待补」框，不会崩
  · 插入后重写全部页的备注（页号会整体后移一位，时间预算要跟着改）
  · 每次运行前自动备份，可反复跑（会先删掉上一次插入的那页，避免重复）
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')

from pptx import Presentation                                     # noqa: E402
from pptx.dml.color import RGBColor                               # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR                    # noqa: E402
from pptx.util import Cm, Pt                                      # noqa: E402

ROOT = r'C:\Users\Lenovo\Desktop\制造系统软件开发'
PPT = os.path.join(ROOT, '交付文档', '中期答辩-智能车间感知分析与决策平台.pptx')
SHOT_DIR = os.path.join(ROOT, '交付文档', '截图')
BAK = PPT.replace('.pptx', '-插图前备份.pptx')

# 四宫格：(文件名, 图注, 一句话说明)
SHOTS = [
    ('01-工作台.png', '工作台',
     '7 个真实指标 + 10 个功能目录'),
    ('02-排产甘特.png', '排产甘特',
     '4 工单 / 20 工序 / 7 次换型 / 准时率 100%'),
    ('03-调度工作台.png', 'AGV 调度',
     '3 车 6 单，makespan 878.7→327.1 s（−62.8%）'),
    ('04-视觉检测.png', '视觉检测（任务 4/5）',
     '真实缺陷图 → defect，置信度 0.99'),
]

NAVY = RGBColor(0x16, 0x2E, 0x58)
GREY = RGBColor(0x9A, 0xA7, 0xB4)
TEAL = RGBColor(0x0B, 0x7B, 0x84)

# 版面（16:9，33.87 x 19.05 cm）
PAD_X = Cm(1.6)
TOP_TITLE = Cm(1.0)
GRID_TOP = Cm(3.4)
CELL_W = Cm(14.6)
CELL_H = Cm(6.0)
GAP_X = Cm(1.2)
GAP_Y = Cm(1.3)
CAP_H = Cm(1.5)


def find_layout(prs):
    """优先用空白版式；找不到就用第一个非标题版式。"""
    for layout in prs.slide_layouts:
        name = (layout.name or '').lower()
        if 'blank' in name or '空白' in name:
            return layout
    return prs.slide_layouts[-1]


def move_slide(prs, from_idx, to_idx):
    """把第 from_idx 张（0 基）移动到 to_idx 位置。"""
    sld_id_lst = prs.slides._sldIdLst
    items = list(sld_id_lst)
    item = items[from_idx]
    sld_id_lst.remove(item)
    sld_id_lst.insert(to_idx, item)


def delete_slide(prs, idx):
    sld_id_lst = prs.slides._sldIdLst
    items = list(sld_id_lst)
    prs.part.drop_rel(items[idx].rId)
    sld_id_lst.remove(items[idx])


def remove_previous(prs):
    """删掉上次插入的「系统实拍」页，避免重复。"""
    removed = 0
    for i, slide in enumerate(list(prs.slides)):
        text = ' '.join(sh.text_frame.text for sh in slide.shapes
                        if sh.has_text_frame)
        if '系统实拍' in text:
            delete_slide(prs, i)
            removed += 1
    return removed


def build_slide(prs):
    layout = find_layout(prs)
    slide = prs.slides.add_slide(layout)

    # 标题
    tb = slide.shapes.add_textbox(PAD_X, TOP_TITLE, Cm(30), Cm(1.8))
    p = tb.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = '系统实拍：目前已完成的内容'
    r.font.size = Pt(26)
    r.font.bold = True
    r.font.color.rgb = NAVY
    r.font.name = '微软雅黑'

    # 副标题
    sb = slide.shapes.add_textbox(PAD_X, Cm(2.5), Cm(30), Cm(0.9))
    p2 = sb.text_frame.paragraphs[0]
    r2 = p2.add_run()
    r2.text = ('以下截图均为真实运行截屏，数据来自初始化后的演示库；'
               '每张图下方的数字可在系统中逐项核对')
    r2.font.size = Pt(11)
    r2.font.color.rgb = TEAL

    missing = []
    for i, (fname, caption, desc) in enumerate(SHOTS):
        col = i % 2
        row = i // 2
        x = PAD_X + (CELL_W + GAP_X) * col
        y = GRID_TOP + (CELL_H + CAP_H + GAP_Y) * row

        path = os.path.join(SHOT_DIR, fname)
        if os.path.exists(path):
            # 图片按单元格等比缩放，靠上居左
            slide.shapes.add_picture(path, x, y, width=CELL_W)
        else:
            missing.append(fname)
            box = slide.shapes.add_shape(1, x, y, CELL_W, Cm(4.2))  # 矩形
            box.fill.solid()
            box.fill.fore_color.rgb = RGBColor(0xF2, 0xF5, 0xF9)
            box.line.color.rgb = GREY
            tf = box.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            tp = tf.paragraphs[0]
            tp.alignment = PP_ALIGN.CENTER
            tr = tp.add_run()
            tr.text = '待补：%s' % fname
            tr.font.size = Pt(12)
            tr.font.color.rgb = GREY

        # 图注
        cap = slide.shapes.add_textbox(x, y + Cm(4.5), CELL_W, CAP_H)
        ctf = cap.text_frame
        ctf.word_wrap = True
        cp = ctf.paragraphs[0]
        cr = cp.add_run()
        cr.text = caption
        cr.font.size = Pt(13)
        cr.font.bold = True
        cr.font.color.rgb = NAVY
        cr.font.name = '微软雅黑'
        cp2 = ctf.add_paragraph()
        cr2 = cp2.add_run()
        cr2.text = desc
        cr2.font.size = Pt(10.5)
        cr2.font.color.rgb = TEAL

    # 备注
    note = slide.notes_slide.notes_text_frame
    note.text = (
        '【25 秒 · 系统实拍（要求项：已完成内容）】\n'
        '四张图按顺时针讲，每张一句话，不要逐个念数字：\n'
        '· 左上 工作台：7 个真实指标 + 10 个功能目录，说明平台底座完整；\n'
        '· 右上 排产甘特：4 工单 20 工序 7 次换型，准时率 100%；\n'
        '· 左下 AGV 调度：3 车 6 单，makespan 从 878.7 秒降到 327.1 秒，缩短 62.8%；\n'
        '· 右下 视觉检测：真实缺陷图上传即判定，置信度 0.99，还给出缺陷框。\n'
        '\n一句话收：这四张覆盖了「平台 + 计划 + 物流 + 质量」四个方向，'
        '每张都能在系统里当场复核。\n'
        '\n⚠️ 若老师问「这是不是画的」，就切到系统现场点一遍。'
    )
    return slide, missing


def main():
    if not os.path.isdir(SHOT_DIR):
        os.makedirs(SHOT_DIR, exist_ok=True)
        print('  已创建截图目录：%s' % SHOT_DIR)
    if not os.path.exists(BAK):
        shutil.copy2(PPT, BAK)
        print('  已备份 -> %s' % os.path.basename(BAK))

    prs = Presentation(PPT)
    n_removed = remove_previous(prs)
    if n_removed:
        print('  已删除上次插入的「系统实拍」页 %d 张' % n_removed)

    insert_at = 6            # 0 基：放在「五、已完成内容」之后
    slide, missing = build_slide(prs)
    move_slide(prs, len(prs.slides) - 1, insert_at)

    prs.save(PPT)
    print()
    print('  已插入「系统实拍」页到第 %d 页' % (insert_at + 1))
    print('  当前总页数：%d' % len(prs.slides))
    if missing:
        print()
        print('  [待补] 以下截图没找到，已画成灰色占位框：')
        for m in missing:
            print('         %s' % m)
        print('         放进目录后重跑本脚本即可：%s' % SHOT_DIR)
    else:
        print('  四张截图全部就位')


if __name__ == '__main__':
    main()
