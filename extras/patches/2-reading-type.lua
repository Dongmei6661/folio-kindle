-- KOReader 2026.07.1. Use the same Chinese face in menus and in Bookshelf.
local Font = require("ui/font")
local song = "LXGWNeoZhiSongPlus.ttf"
if not Font:getFace(song, 20) then return end
table.insert(Font.fallbacks, 2, song)
for key, face in pairs(Font.fontmap) do
    if face == "NotoSans-Regular.ttf" or face == "NotoSans-Bold.ttf" then
        Font.fontmap[key] = song
    end
end

local ReaderFont = require("apps/reader/modules/readerfont")
local Screen = require("device").screen
local styles = {
    zh = { face = "LXGW Neo ZhiSong Plus", size = 24, height = "1.72", indent = "2", align = "justify" },
    en = { face = "Bookerly", size = 23, height = "1.42", indent = "1.2", align = "left" },
}

local function apply(self, settings)
    local ui, doc = self.ui, self.ui.document
    local props = doc:getProps()
    local lang = (props.language or ""):lower():match("^%a+")
    if lang == "eng" then lang = "en" end
    if lang == "zho" or lang == "chi" or lang == "cmn" then lang = "zh" end
    local style = styles[lang]
    if not style then return end

    -- Apply once per book; preserve subsequent manual changes to font and size.
    if settings:readSetting("reading_type_v1") ~= lang then
        self.font_face = style.face
        self.configurable.font_size = style.size
        self.configurable.font_base_weight = 0
        self.configurable.line_spacing = 100 -- CSS below supplies the actual line height
        doc:setFontFace(style.face)
        doc:setFontSize(Screen:scaleBySize(style.size))
        doc:setFontBaseWeight(0)
        doc:setInterlineSpacePercent(100)
        settings:saveSetting("reading_type_v1", lang)
    end

    local tweaks = ui.styletweak
    local base = tweaks.getCssText
    local css = ([[
body, article, section, div, p, p span { font-family: inherit !important; }
p {
    line-height: %s !important;
    text-align: %s !important;
    text-indent: %sem !important;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
}
p + p { margin-top: 0.35em !important; }
]]):format(style.height, style.align, style.indent)
    function tweaks:getCssText()
        local original = base(self)
        if not self.enabled then return original end
        return (original or "") .. "\n" .. css
    end
    doc:setStyleSheet(ui.typeset.css, tweaks:getCssText())
end

-- The language is available after loading the book and before page layout.
local previous = ReaderFont.onPreRenderDocument
function ReaderFont:onPreRenderDocument(settings)
    local ok, err = pcall(apply, self, settings)
    if not ok then require("logger").warn("Reading typography:", err) end
    if previous then return previous(self, settings) end
end
