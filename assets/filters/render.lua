-- Pass 2: maps druckreif constructs to backend macros defined in the templates.
local typst = FORMAT:match('typst') ~= nil
local ALERTS = { note = true, tip = true, important = true, warning = true, caution = true }

local function raw(text) return pandoc.RawBlock(typst and 'typst' or 'latex', text) end

local function Div(e)
  if e.classes:includes('druckreif-pagebreak') then
    return raw(typst and '#pagebreak(weak: true)' or '\\clearpage')
  end
  local kind = e.classes[1]
  if not ALERTS[kind] then return nil end
  local body = pandoc.List(e.content)
  if body[1] and body[1].t == 'Div' and body[1].classes:includes('title') then body:remove(1) end
  local out = pandoc.List({ raw(typst and ('#druckreif-alert("' .. kind .. '")[') or ('\\begin{druckreifalert}{' .. kind .. '}')) })
  out:extend(body)
  out:insert(raw(typst and ']' or '\\end{druckreifalert}'))
  return out
end

local EMOJI_BLOCKS = {}
for _, range in ipairs({ { 0x231A, 0x231B }, { 0x23E9, 0x23F3 }, { 0x25FD, 0x25FE }, { 0x2614, 0x2615 }, { 0x2648, 0x2653 }, { 0x267F, 0x267F },
  { 0x2693, 0x2693 }, { 0x26A0, 0x26A1 }, { 0x26AA, 0x26AB }, { 0x26BD, 0x26BE }, { 0x26C4, 0x26C5 }, { 0x26CE, 0x26CE }, { 0x26D4, 0x26D4 },
  { 0x26EA, 0x26EA }, { 0x26F2, 0x26F5 }, { 0x26FA, 0x26FA }, { 0x26FD, 0x26FD }, { 0x2705, 0x2705 }, { 0x270A, 0x270B }, { 0x2728, 0x2728 },
  { 0x274C, 0x274C }, { 0x274E, 0x274E }, { 0x2753, 0x2755 }, { 0x2757, 0x2757 }, { 0x2795, 0x2797 }, { 0x27B0, 0x27B0 }, { 0x27BF, 0x27BF },
  { 0x2B1B, 0x2B1C }, { 0x2B50, 0x2B50 }, { 0x2B55, 0x2B55 } }) do
  for code = range[1], range[2] do EMOJI_BLOCKS[code] = true end
end

local EMOJI_SELECTOR, JOINER = 0xFE0F, 0x200D

local function is_kana(code) return code >= 0x3040 and code <= 0x30FF end
local function is_han(code) return (code >= 0x3400 and code <= 0x9FFF) or (code >= 0xF900 and code <= 0xFAFF) or (code >= 0x20000 and code <= 0x3FFFF) end
local function is_cjk(code) return is_kana(code) or is_han(code) or (code >= 0x3000 and code <= 0x303F) or (code >= 0xFF00 and code <= 0xFFEF) end

local function contains(text, predicate)
  for _, code in utf8.codes(text) do
    if predicate(code) then return true end
  end
  return false
end

-- XeTeX has no font fallback, so symbols and emoji that the text fonts lack get an explicit font.
local function latex_font(code, following)
  if code >= 0x1F000 or EMOJI_BLOCKS[code] or code == JOINER or code == 0x20E3
    or (following == EMOJI_SELECTOR and (code > 0x7F or utf8.char(code):match('[0-9#*]'))) then
    return code <= 0x3FFFF and code >= 0x20000 and nil or '\\druckreifemojifont'
  end
  if (code >= 0x2500 and code <= 0x259F) or (code >= 0x2700 and code <= 0x27BF) then return '\\druckreifmonosymbolfont' end
  if code >= 0x2190 and code <= 0x2BFF then return '\\druckreifsymbolfont' end
end

local function font_runs(text)
  local codes, runs = {}, {}
  for _, code in utf8.codes(text) do codes[#codes + 1] = code end
  for i, code in ipairs(codes) do
    if code ~= EMOJI_SELECTOR then
      local font = latex_font(code, codes[i + 1])
      local last = runs[#runs]
      if last and last.font == font then last.text = last.text .. utf8.char(code)
      else runs[#runs + 1] = { font = font, text = utf8.char(code) } end
    end
  end
  return runs
end

-- The text is untrusted. It has to be escaped after it was split, because removing an emoji selector
-- or adding a group could otherwise turn it into a LaTeX command.
local function with_emoji_font(text, escape)
  local out = ''
  for _, run in ipairs(font_runs(text)) do
    local escaped = escape(run.text)
    out = out .. (run.font == '\\druckreifemojifont' and '{' .. run.font .. '{}' .. escaped .. '}' or escaped)
  end
  return out
end

local function Str(e)
  local japanese = contains(e.text, is_kana)
  if typst then
    if not japanese then return nil end
    return { pandoc.RawInline('typst', '#druckreif-ja['), e, pandoc.RawInline('typst', '];') }
  end
  local out = pandoc.List({})
  for _, run in ipairs(font_runs(e.text)) do
    if run.font then out:insert(pandoc.RawInline('latex', '{' .. run.font .. '{}')) end
    out:insert(pandoc.Str(run.text))
    if run.font then out:insert(pandoc.RawInline('latex', '}')) end
  end
  if japanese then
    out:insert(1, pandoc.RawInline('latex', '{\\druckreifjafont{}'))
    out:insert(pandoc.RawInline('latex', '}'))
  end
  return out
end

local CJK_LABELS = { ja = { figure = '図', contents = '目次' }, zh = { figure = '图', contents = '目录' } }

-- XeTeX takes an emoji selector for a letter, so it would become part of a command such as \textbackslash.
local function clean_pdf_title(doc)
  if doc.meta.pdftitle then
    doc.meta.pdftitle = pandoc.utils.stringify(doc.meta.pdftitle):gsub(utf8.char(EMOJI_SELECTOR), '')
  end
  return doc
end

local function mark_cjk(doc)
  local found = false
  local function check(e) found = found or contains(e.text, is_cjk) end
  doc:walk({ Str = check, Code = check, CodeBlock = check })
  local language = doc.meta.lang and pandoc.utils.stringify(doc.meta.lang):match('^%a+'):lower()
  if found or CJK_LABELS[language] then doc.meta.cjk = language == 'ja' and 'NotoSansJP' or 'NotoSansSC' end
  if CJK_LABELS[language] then doc.meta['cjk-labels'] = CJK_LABELS[language] end
  return doc
end

local ESCAPES = { ['\\'] = '\\textbackslash{}', ['{'] = '\\{', ['}'] = '\\}', ['$'] = '\\$', ['&'] = '\\&', ['#'] = '\\#',
  ['%'] = '\\%', ['_'] = '\\_', ['^'] = '\\textasciicircum{}', ['~'] = '\\textasciitilde{}', ['-'] = '-{}', ["'"] = '\\textquotesingle{}',
  ['`'] = '\\textasciigrave{}', [' '] = '\\ ' }

local function Code(e)
  if typst then return pandoc.Code(e.text) end
  local text = e.text:gsub('(%l)(%u)', '%1\1%2')
  local function escape(run)
    return (run:gsub('.', function(c)
      if c == '\1' then return '\\allowbreak{}' end
      local escaped = ESCAPES[c] or c
      if c:match('[/._%-:=,&?]') then escaped = escaped .. '\\allowbreak{}' end
      if c == ' ' then escaped = '\\ \\allowbreak{}' end
      return escaped
    end))
  end
  return pandoc.RawInline('latex', '\\druckreifcode{' .. with_emoji_font(text, escape) .. '}')
end

-- Typst ends the language at the first other character and prints the rest as code.
local TYPST_LANGUAGES = { ['c++'] = 'cpp', ['c#'] = 'cs', ['f#'] = 'fs' }

local function typst_language(language)
  local name = language and (TYPST_LANGUAGES[language:lower()] or language)
  return name and name:match('^[%a_][%w_-]*$')
end

local function CodeBlock(e)
  local language = e.classes[1]
  if typst then return pandoc.CodeBlock(e.text, pandoc.Attr('', { typst_language(language) })) end
  local block = pandoc.CodeBlock(e.text, pandoc.Attr('', { language or 'default' }))
  local has_emoji = contains(e.text, function(code) return latex_font(code) == '\\druckreifemojifont' end)
  if has_emoji or e.text:find(('[!-~]'):rep(60)) then
    -- Tectonic's fvextra cannot break long words inside highlighted tokens, and emoji need a font switch,
    -- so such blocks are not highlighted.
    local function escape(run)
      return (run:gsub('[\\{}^]', { ['\\'] = '\\textbackslash{}', ['{'] = '\\{', ['}'] = '\\}', ['^'] = '\\textasciicircum{}' }))
    end
    return raw('\\begin{Shaded}\n\\begin{Highlighting}[]\n' .. with_emoji_font(e.text, escape) .. '\n\\end{Highlighting}\n\\end{Shaded}')
  end
  local _, breaks = e.text:gsub('\n', '')
  if breaks >= 15 then return block end
  return { raw('\\keepcodetogethertrue'), block, raw('\\keepcodetogetherfalse') }
end

local PAGE_CHARS = 84

local function Table(t)
  local count = #t.colspecs
  if typst then
    for i = 1, count do
      local align = t.colspecs[i][1]
      t.colspecs[i] = { align == 'AlignDefault' and 'AlignLeft' or align, nil }
    end
    return t
  end
  local natural, word = {}, {}
  for i = 1, count do natural[i], word[i] = 1, 1 end
  local function measure(rows)
    for _, row in ipairs(rows) do
      for i, cell in ipairs(row.cells) do
        local text = pandoc.utils.stringify(cell.contents)
        natural[i] = math.max(natural[i] or 1, utf8.len(text) or #text)
        for w in text:gmatch('[^%s/.%-]+') do word[i] = math.max(word[i] or 1, utf8.len(w) or #w) end
      end
    end
  end
  measure(t.head.rows)
  t.head.rows = t.head.rows:map(function(row)
    row.cells = row.cells:map(function(cell)
      cell.contents = cell.contents:map(function(block)
        if block.t == 'Plain' then return pandoc.Plain({ pandoc.Strong(block.content) }) end
        return block
      end)
      return cell
    end)
    return row
  end)
  for _, body in ipairs(t.bodies) do measure(body.body) end
  local total = 0
  for i = 1, count do total = total + natural[i] + 2 end
  if total <= PAGE_CHARS then
    for i = 1, count do t.colspecs[i] = { t.colspecs[i][1], nil } end
    return t
  end
  local weights, sum = {}, 0
  for i = 1, count do
    weights[i] = math.max(math.min(natural[i], 60) ^ 0.7 * 2, word[i] + 2)
    sum = sum + weights[i]
  end
  for i = 1, count do t.colspecs[i] = { t.colspecs[i][1], weights[i] / sum } end
  return t
end

-- LaTeX may break a page between a heading and a table, so headings directly before a table reserve room.
local function keep_headings_with_tables(blocks)
  if typst then return nil end
  local out, index = pandoc.List(), 1
  while index <= #blocks do
    local last = index
    while blocks[last] and blocks[last].t == 'Header' do last = last + 1 end
    if last > index and blocks[last] and blocks[last].t == 'Table' then
      out:insert(raw('\\druckreifneedlines{' .. (6 + 3 * (last - index)) .. '}'))
    end
    for i = index, math.max(last - 1, index) do out:insert(blocks[i]) end
    index = math.max(last, index + 1)
  end
  return out
end

-- The setting makes every footnote a little taller, so only documents that need it get it.
local function mark_code_in_notes(doc)
  doc:walk({ Note = function(note)
    note:walk({ CodeBlock = function() doc.meta['code-in-notes'] = true end })
  end })
  return doc
end

-- LaTeX cannot strike through a footnote mark, so it follows after the struck text.
local function Strikeout(e)
  if typst then return nil end
  local out = pandoc.List()
  out:insert(e:walk({ Note = function(note) out:insert(note) return {} end }))
  if #out == 1 then return nil end
  out:insert(1, out:remove())
  return out
end

local moved_count = 0

local function is_short(note)
  return #note.content == 1 and (note.content[1].t == 'Para' or note.content[1].t == 'Plain')
end

-- LaTeX cannot read several paragraphs or code in a footnote inside a heading, a link or an alert,
-- so only the mark stays there, and the text follows after the block.
local function move_long_notes(blocks)
  if typst then return nil end
  local out = pandoc.List()
  for _, block in ipairs(blocks) do
    local texts = pandoc.List()
    local function leave_marks(e)
      return e:walk({ Note = function(note)
        if is_short(note) then return nil end
        moved_count = moved_count + 1
        local text, start = pandoc.List(note.content), '\\pandocfootnotetext{moved' .. moved_count .. '}{'
        if text[1].t == 'Para' then text[1].content:insert(1, pandoc.RawInline('latex', start)) else text:insert(1, raw(start)) end
        text:insert(raw('}'))
        texts:extend(text)
        return pandoc.RawInline('latex', '\\pandocfootnotemark{moved' .. moved_count .. '}')
      end })
    end
    if block.t == 'Header' or (block.t == 'Div' and ALERTS[block.classes[1]]) then block = leave_marks(block)
    elseif block.t == 'Para' or block.t == 'Plain' or block.t == 'Table' then block = block:walk({ Link = leave_marks }) end
    out:insert(block)
    out:extend(texts)
  end
  return out
end

local function is_check(item)
  local first = item[1] and item[1].content and item[1].content[1]
  return first and first.t == 'Str' and (first.text == '☐' or first.text == '☒')
end

local function BulletList(list)
  for _, item in ipairs(list.content) do
    if not is_check(item) then return nil end
  end
  for _, item in ipairs(list.content) do
    local done = item[1].content[1].text == '☒'
    item[1].content[1] = pandoc.RawInline(typst and 'typst' or 'latex',
      typst and ('#druckreif-check(' .. tostring(done) .. ')') or ('\\druckreifcheck{' .. (done and '1' or '0') .. '}'))
  end
  return {
    raw(typst and '#[#set list(marker: none, body-indent: 0pt)' or '\\begin{druckreifchecklist}'), list,
    raw(typst and ']' or '\\end{druckreifchecklist}'),
  }
end

local QUOTES = {
  en = { '“', '”', '‘', '’' }, nl = { '“', '”', '‘', '’' }, pt = { '“', '”', '‘', '’' },
  de = { '„', '“', '‚', '‘' }, ['de-CH'] = { '«', '»', '‹', '›' }, fr = { '« ', ' »', '“', '”' },
  ru = { '«', '»', '„', '“' }, zh = { '“', '”', '‘', '’' }, ja = { '「', '」', '『', '』' },
  es = { '«', '»', '“', '”' }, it = { '«', '»', '“', '”' }, sv = { '”', '”', '’', '’' },
  da = { '»', '«', '›', '‹' }, nb = { '«', '»', '‘', '’' },
}
local quotes = QUOTES.en

local function Meta(meta)
  local language = meta.lang and pandoc.utils.stringify(meta.lang) or 'en'
  quotes = QUOTES[language] or QUOTES[language:match('^%a+'):lower()] or QUOTES.en
end

local function Quoted(e)
  local offset = e.quotetype == 'DoubleQuote' and 0 or 2
  local out = pandoc.List({ pandoc.Str(quotes[offset + 1]) })
  out:extend(e.content)
  out:insert(pandoc.Str(quotes[offset + 2]))
  return out
end

return { { Pandoc = mark_code_in_notes }, { Strikeout = Strikeout }, { Blocks = keep_headings_with_tables }, { traverse = 'topdown', Blocks = move_long_notes }, { Pandoc = clean_pdf_title }, { Pandoc = mark_cjk }, { Meta = Meta }, { Quoted = Quoted },
  { Div = Div, Code = Code, CodeBlock = CodeBlock, Table = Table, BulletList = BulletList }, { Str = Str } }
