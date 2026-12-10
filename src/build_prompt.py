"""semantic dict -> Chinese prompt text, pure string assembly, no API calls.

The generated text is intentionally self-contained: a reader (human or model)
can answer "what is in this picture" without decoding a single image pixel.
"""

CATEGORY_ZH = {
    "cat": "猫",
    "cup": "杯子",
    "coffee_cup": "咖啡杯",
    "saucer": "杯碟",
    "dog": "狗",
    "person": "人",
    "window": "窗户",
    "cushion": "坐垫",
    "table": "桌子",
    "chair": "椅子",
    "coffee_cup": "咖啡杯",
    "signboard": "招牌",
    "book": "书",
    "plant": "植物",
    "lamp": "灯",
    "car": "汽车",
}

PREDICATE_ZH = {
    "left_of": "位于左侧",
    "right_of": "位于右侧",
    "above": "位于上方",
    "below": "位于下方",
    "in_front_of": "位于前方",
    "behind": "位于后方",
    "inside": "位于内部",
    "on": "位于其上",
    "under": "位于其下",
    "holding": "持有",
    "wearing": "穿戴",
    "near": "靠近",
    "far_from": "远离",
    "occluded_by": "被遮挡",
    "attached_to": "附着于",
    "same_as": "等同于",
    "other": "其他关系",
}

LANGUAGE_ZH = {"en": "英语", "zh-CN": "简体中文", "ja": "日语", "und": "语种未知"}


def _category_label(category):
    """Always keep the raw English category so machine checks can find it."""
    if not isinstance(category, str) or not category:
        return "unknown（未知物体）"
    zh = CATEGORY_ZH.get(category)
    return f"{category}（{zh}）" if zh else f"{category}（物体）"


def _bbox_text(bbox):
    if not isinstance(bbox, dict):
        return "位置未知"
    coords = bbox.get("coords_norm")
    if not isinstance(coords, list) or len(coords) != 4:
        return "位置未知"
    numbers = ", ".join(f"{float(value):.3f}" for value in coords)
    return f"归一化框 [{numbers}]"


def _region_text(bbox):
    if not isinstance(bbox, dict):
        return ""
    coords = bbox.get("coords_norm")
    if not isinstance(coords, list) or len(coords) != 4:
        return ""
    center_x = (float(coords[0]) + float(coords[2])) / 2.0
    center_y = (float(coords[1]) + float(coords[3])) / 2.0
    vertical = "上部" if center_y < 0.34 else ("下部" if center_y > 0.66 else "中部")
    horizontal = "左" if center_x < 0.34 else ("右" if center_x > 0.66 else "")
    if vertical == "中部" and not horizontal:
        return "画面中央"
    return f"画面{horizontal}{vertical}"


def _confidence_text(value, prefix="置信度"):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{prefix} {float(value):.2f}"
    return f"{prefix} 未知"


def build_prompt(semantic, question=None):
    """Build a self-contained Chinese prompt from a validated semantic dict."""
    lines = []
    lines.append("# 随图 AI 语义层（供大模型免像素读取）")

    notice = None
    extensions = semantic.get("extensions")
    if isinstance(extensions, dict):
        demo_notice = extensions.get("x_demo_notice")
        if isinstance(demo_notice, dict):
            notice = demo_notice.get("data_status")
    if notice:
        lines.append(
            f"【数据声明】本语义层的识别结果为「{notice}」，仅用于演示格式与读取流程，"
            "不代表任何真实 AI 识别结果。"
        )
    lines.append("说明：以下内容由随图语义层直接读出，回答时无需查看图片像素。")

    caption = semantic.get("caption") if isinstance(semantic.get("caption"), dict) else {}
    short = caption.get("short")
    if isinstance(short, str) and short:
        lines.append(f"【一句话描述】{short}")
    detailed = caption.get("detailed")
    if isinstance(detailed, str) and detailed:
        lines.append(f"【详细描述】{detailed}")
    tags = caption.get("tags")
    if isinstance(tags, list) and tags:
        lines.append("【场景标签】" + "、".join(str(tag) for tag in tags))
    if "confidence" in caption:
        lines.append("【整体描述置信度】" + _confidence_text(caption["confidence"]))

    objects = semantic.get("objects")
    lines.append("【物体清单】")
    if isinstance(objects, list) and objects:
        for index, obj in enumerate(objects, 1):
            if not isinstance(obj, dict):
                continue
            bbox = obj.get("bbox_2d")
            region = _region_text(bbox)
            location = f"{region}（{_bbox_text(bbox)}）" if region else _bbox_text(bbox)
            line = (
                f"{index}. {_category_label(obj.get('category'))}｜"
                f"{_confidence_text(obj.get('confidence'))}｜位置 {location}"
            )
            attributes = obj.get("attributes")
            if isinstance(attributes, list) and attributes:
                line += "｜属性 " + "、".join(str(item) for item in attributes)
            lines.append(line)
    else:
        lines.append("（图中未给出物体检测结果）")

    ocr = semantic.get("ocr")
    lines.append("【图中文字】")
    ocr_texts = ocr.get("texts") if isinstance(ocr, dict) else None
    if isinstance(ocr_texts, list) and ocr_texts:
        for index, text in enumerate(ocr_texts, 1):
            if not isinstance(text, dict):
                continue
            content = text.get("content")
            language = text.get("language")
            language_text = LANGUAGE_ZH.get(language, language)
            bbox = text.get("bbox_2d")
            region = _region_text(bbox)
            location = f"{region}（{_bbox_text(bbox)}）" if region else _bbox_text(bbox)
            lines.append(
                f"{index}. 文字「{content}」｜语言 {language_text}（{language}）｜"
                f"{_confidence_text(text.get('confidence'))}｜{location}"
            )
    else:
        lines.append("（图中未检出文字）")

    persons = semantic.get("persons")
    if isinstance(persons, list) and persons:
        lines.append("【人物】")
        for index, person in enumerate(persons, 1):
            if not isinstance(person, dict):
                continue
            line = f"{index}. 人物｜{_confidence_text(person.get('confidence'))}｜{_bbox_text(person.get('bbox_2d'))}"
            attributes = person.get("attributes")
            if isinstance(attributes, dict):
                hints = []
                for key, label in (("age_range", "年龄段"), ("gender_presentation", "外观呈现")):
                    if key in attributes:
                        hints.append(f"{label} {attributes[key]}")
                if attributes.get("is_hypothesized") is True:
                    hints.append("以上为推测属性，不得当作确定事实")
                if hints:
                    line += "｜" + "，".join(hints)
            lines.append(line)

    faces = semantic.get("faces")
    if isinstance(faces, list) and faces:
        lines.append("【人脸】")
        for index, face in enumerate(faces, 1):
            if not isinstance(face, dict):
                continue
            line = f"{index}. 人脸｜{_confidence_text(face.get('confidence'))}｜{_bbox_text(face.get('bbox_2d'))}"
            if "emotion" in face:
                line += f"｜表情 {face['emotion']}（推测）"
            if face.get("identity"):
                line += f"｜身份 {face['identity']}"
            lines.append(line)

    style = semantic.get("visual_style")
    if isinstance(style, dict) and style:
        lines.append("【视觉风格】")
        colors = style.get("dominant_colors")
        if isinstance(colors, list) and colors:
            color_text = "、".join(
                f"{color.get('hex')} 占 {float(color.get('proportion', 0)):.0%}"
                for color in colors
                if isinstance(color, dict) and "hex" in color
            )
            if color_text:
                lines.append(f"- 主色板：{color_text}")
        for key, label in (
            ("category", "风格大类"), ("lighting", "光线"), ("tone", "色调"),
            ("mood", "氛围"), ("sub_style", "细分风格"),
        ):
            if key in style:
                value = style[key]
                if isinstance(value, list):
                    value = "、".join(str(item) for item in value)
                lines.append(f"- {label}：{value}")

    relations = semantic.get("spatial_relations")
    if isinstance(relations, list) and relations:
        lines.append("【空间关系】")
        for relation in relations:
            if not isinstance(relation, dict):
                continue
            predicate = relation.get("predicate")
            predicate_text = PREDICATE_ZH.get(predicate, predicate)
            target = relation.get("object_id") or relation.get("object_label") or "背景"
            lines.append(
                f"- {relation.get('subject_id')} {predicate_text} {target}"
                f"（{_confidence_text(relation.get('confidence'))}）"
            )

    depth = semantic.get("depth")
    if isinstance(depth, dict) and depth.get("depth_order"):
        lines.append("【远近排序】由近到远：" + " -> ".join(str(item) for item in depth["depth_order"]))

    provenance = semantic.get("provenance")
    if isinstance(provenance, dict):
        model_text = []
        models = provenance.get("models")
        if isinstance(models, list):
            for model in models:
                if isinstance(model, dict):
                    model_text.append(
                        f"{model.get('name')}({model.get('task')}, 版本 {model.get('version')}, "
                        f"阈值 {model.get('confidence_threshold')})"
                    )
        lines.append(
            "【溯源摘要】识别管线 "
            f"{provenance.get('pipeline_name')} v{provenance.get('pipeline_version')}，"
            f"识别时间 {provenance.get('recognition_time')}，"
            f"模型：{'；'.join(model_text) if model_text else '未提供'}，"
            f"全局阈值 {provenance.get('global_confidence_threshold', '未声明')}。"
        )

    if question:
        lines.append(f"【问题】{question}")
        lines.append("请仅依据以上语义文本作答，不要读取或推测图片像素。")
    else:
        lines.append("请仅依据以上语义文本回答「图里有什么」，不要读取或推测图片像素。")

    return "\n".join(lines)
