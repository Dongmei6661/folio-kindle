return {
    name = "一页 · 静读",
    description = "章节、预计剩余时间、全书进度和时钟",
    author = "OnePage",
    positions = {
        tl = {lines = {}}, tr = {lines = {}},
        tc = {lines = {"%chap_title"}, line_font_size = {13}},
        bl = {lines = {"%chap_time_left"}, line_font_size = {13}},
        bc = {lines = {"%book_pct"}, line_font_size = {13}},
        br = {lines = {"%time_24h"}, line_font_size = {13}},
    },
    progress_bars = {{
        enabled = true, type = "book", style = "solid", height = 4,
        v_anchor = "bottom", margin_v = 0, margin_left = 0, margin_right = 0, chapter_ticks = "off",
    }},
}
