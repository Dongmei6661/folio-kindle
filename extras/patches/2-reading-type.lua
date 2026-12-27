-- KOReader 2026.07.1. Profiles use a CSS line height multiplied by 120%.
-- FOLIO_STYLES_BEGIN
local styles = {
    zh = { face = "LXGW Neo ZhiSong Plus", size = 24, height = "146%", gap = "0.65", gamma = 28, tracking = "0.02", rule = "0.8", indent = "2", align = "justify", revision = "zh-1" },
    en = { face = "Bookerly", size = 23, height = "135%", gap = "0.65", gamma = 21, tracking = "0.01", rule = "1.1", indent = "1.2", align = "left", words = 110, revision = "en-1" },
}
-- FOLIO_STYLES_END

local Font = require("ui/font")
local ReaderFont = require("apps/reader/modules/readerfont")
local Screen = require("device").screen
local song = "LXGWNeoZhiSongPlus.ttf"
if styles.zh.face == "LXGW Neo ZhiSong Plus" and Font:getFace(song, 20) then
    table.insert(Font.fallbacks, 2, song)
    for key, face in pairs(Font.fontmap) do
        if face == "NotoSans-Regular.ttf" or face == "NotoSans-Bold.ttf" then
            Font.fontmap[key] = song
        end
    end
end

local function installed(face)
    if not face or face == "" then return false end
    local cre = require("document/credocument"):engineInit()
    for _, name in ipairs(cre.getFontFaces()) do
        if name == face then return true end
    end
    return false
end

local function apply(self, settings)
    local ui, doc = self.ui, self.ui.document
    local props = doc:getProps()
    local lang = (props.language or ""):lower():match("^%a+")
    if lang == "eng" then lang = "en" end
    if lang == "zho" or lang == "chi" or lang == "cmn" then lang = "zh" end
    if not styles[lang] then return end
    -- Keep prior per-book language corrections without matching filenames.
    local previous_lang = settings:readSetting("reading_type_v1")
    if styles[previous_lang] then lang = previous_lang end
    local style = styles[lang]
    local revision = lang .. ":" .. style.revision
    local migrate = settings:readSetting("folio_reading_profile") ~= revision
    if migrate then
        -- Apply once per profile. Later changes on the reader take precedence.
        if installed(style.face) then
            self.font_face = style.face
            doc:setFontFace(style.face)
        end
        self.configurable.font_size = style.size
        self.configurable.font_base_weight = 0
        self.configurable.font_gamma = style.gamma
        doc:setFontSize(Screen:scaleBySize(style.size))
        doc:setFontBaseWeight(0)
        doc:setGammaIndex(style.gamma)
        if lang == "en" then
            self.configurable.word_spacing = {style.words or 110, 95}
            doc:setWordSpacing(self.configurable.word_spacing)
        end
        -- Enable standard CSS units in books using legacy rendering.
        if self.configurable.render_dpi == 0 then
            self.configurable.render_dpi = 96
            doc:setRenderDPI(96)
        end
        self.configurable.line_spacing = 120
        doc:setInterlineSpacePercent(120)
    end

    local tweaks = ui.styletweak
    local base = tweaks.getCssText
    local css = ([[
body, article, section, div, p, p span { font-family: inherit !important; }
p, p.para-indent, p.para-indent-spaceabove, div.para, div.paragraph {
    -cr-hint: late;
    line-height: %s !important;
    letter-spacing: %sem !important;
    text-align: %s !important;
    text-indent: %sem !important;
    margin-top: 0 !important;
    margin-bottom: %sem !important;
}
p + p { -cr-hint: late; margin-top: 0 !important; }
p span { line-height: inherit !important; letter-spacing: inherit !important; }
hr, p.SectionSeparator, div.SectionSeparator, p.sectionSeparator, p.section-separator,
p.scene_break, div.scene_break, p.spacebreak, p.starbreak, p.separator, p.divider, p.ornament, p.scene-break, p.scenebreak,
div.separator, div.divider, div.ornament, div.scene-break, div.scenebreak,
p.asterism, p.dinkus, p.section-break, div.section-break {
    -cr-hint: late;
    margin-top: %sem !important;
    margin-bottom: %sem !important;
    text-indent: 0 !important;
    text-align: center !important;
    page-break-inside: avoid;
}
h1 + p, h2 + p, h3 + p { margin-top: %sem !important; }

]]):format(style.height, style.tracking, style.align, style.indent, style.gap, style.rule, style.rule, style.gap)
    function tweaks:getCssText()
        local original = base(self)
        if not self.enabled then return original end
        return (original or "") .. "\n" .. css
    end
    doc:setStyleSheet(ui.typeset.css, tweaks:getCssText())
    if migrate then
        settings:saveSetting("folio_reading_profile", revision)
    end
end

-- The language is available after loading the book and before page layout.
local previous = ReaderFont.onPreRenderDocument
function ReaderFont:onPreRenderDocument(settings)
    local ok, err = pcall(apply, self, settings)
    if not ok then require("logger").warn("Reading typography:", err) end
    if previous then return previous(self, settings) end
end
