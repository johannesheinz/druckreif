-- Pass 1: rejects unsafe content and reduces the document to the supported dialect.
local REJECT = 'druckreif-reject: '

local function reject(message)
  io.stderr:write(REJECT .. message .. '\n')
  os.exit(3)
end

local MATH_COMMANDS = {}
for name in ([[
alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho varrho sigma
varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
frac dfrac tfrac sqrt sum prod int iint iiint oint lim limsup liminf max min sup inf log ln lg exp sin cos tan cot sec csc
arcsin arccos arctan sinh cosh tanh det dim ker gcd deg arg Pr hom mod bmod pmod binom
left right big Big bigg Bigg bigl bigr Bigl Bigr middle langle rangle lceil rceil lfloor rfloor lvert rvert lVert rVert vert Vert mid
cdot cdots ldots dots vdots ddots times div pm mp ast star circ bullet oplus otimes odot
le leq ge geq ne neq equiv approx sim simeq cong propto ll gg prec succ in notin ni subset subseteq supset supseteq
cup cap setminus emptyset varnothing forall exists nexists neg lnot land lor wedge vee implies iff
to gets rightarrow leftarrow leftrightarrow Rightarrow Leftarrow Leftrightarrow mapsto longrightarrow longmapsto uparrow downarrow
infty partial nabla hbar ell Re Im aleph angle perp parallel top bot vdash models therefore because
mathbf mathrm mathit mathsf mathtt mathcal mathbb mathfrak mathscr boldsymbol text textbf textit textrm operatorname
hat bar vec dot ddot tilde widehat widetilde overline underline overbrace underbrace overset underset stackrel
quad qquad limits nolimits displaystyle textstyle begin end hline colon lbrace rbrace prime
bigcup bigcap bigoplus bigotimes bigvee bigwedge coprod
]]):gmatch('%a+') do MATH_COMMANDS[name] = true end

local MATH_ENVIRONMENTS = { matrix = true, pmatrix = true, bmatrix = true, Bmatrix = true, vmatrix = true, Vmatrix = true,
  cases = true, aligned = true, gathered = true, split = true, array = true }

local function check_math(text)
  if text:find('^^', 1, true) then reject('math contains ^^ notation') end
  if text:find('[%%#]') then reject('math contains an unsupported character') end
  for name in text:gmatch('\\(%a+)') do
    if not MATH_COMMANDS[name] then reject('math command \\' .. name .. ' is not supported') end
  end
  for _, keyword in ipairs({ 'begin', 'end' }) do
    for rest in text:gmatch('\\' .. keyword .. '(.?[^}]*)') do
      local environment = rest:match('^%s*{(%a+)$')
      if not environment or not MATH_ENVIRONMENTS[environment] then reject('math environment is not supported') end
    end
  end
end

local function raw_html(element, page_break, line_break)
  local text = element.text:gsub('^%s+', ''):gsub('%s+$', '')
  if element.format == 'html' then
    if page_break and text == '<!-- pagebreak -->' then return page_break end
    if text:match('^<!%-%-.-%-%->$') and not text:sub(5, -4):find('-->', 1, true) then return {} end
    if line_break and text:match('^<br%s*/?>$') then return line_break end
  end
  reject('raw ' .. element.format .. ' is not supported: ' .. text:sub(1, 60):gsub('%s+', ' '))
end

-- The path check covers only images in the text, and LaTeX would also read files outside the document folder.
local function reject_images(value)
  local kind = pandoc.utils.type(value)
  if kind == 'Inlines' or kind == 'Blocks' then
    value:walk({ Image = function() reject('images are not supported in the metadata') end })
  elseif type(value) == 'table' then
    for _, child in pairs(value) do reject_images(child) end
  end
end

-- Pandoc turns attributes such as typst:fill into Typst code, so only checked image sizes are kept.
local function without_attributes(e)
  e.attributes = {}
  return e
end

-- Pandoc writes the language unescaped behind the backticks of Typst, so a backtick in it would end the code block.
local function code_block(e)
  local language = e.classes[1]
  local is_safe = language and language:match('^[%w_+#.-]+$')
  return pandoc.CodeBlock(e.text, pandoc.Attr('', is_safe and { language } or {}))
end

local function image_size(e)
  local kept = {}
  for _, key in ipairs({ 'width', 'height' }) do
    local value = e.attributes[key]
    if value then
      if not value:match('^%d+%.?%d*%%?$') and not value:match('^%d+%.?%d*[cm]m$') and not value:match('^%d+%.?%d*[ip][nxt]$') then
        reject('image size is not supported: ' .. value:sub(1, 40))
      end
      kept[key] = value
    end
  end
  e.attributes = kept
  return e
end

local function plain_table(t)
  local function clean(rows)
    for _, row in ipairs(rows) do
      row.attr = pandoc.Attr()
      for _, cell in ipairs(row.cells) do cell.attr = pandoc.Attr() end
    end
  end
  t.attr, t.head.attr, t.foot.attr = pandoc.Attr(), pandoc.Attr(), pandoc.Attr()
  clean(t.head.rows)
  clean(t.foot.rows)
  for _, body in ipairs(t.bodies) do
    body.attr = pandoc.Attr()
    clean(body.head)
    clean(body.body)
  end
  return t
end

local META = { title = true, subtitle = true, author = true, date = true, lang = true, toc = true }

return { {
  RawBlock = function(e) return raw_html(e, pandoc.Div({}, pandoc.Attr('', { 'druckreif-pagebreak' })), nil) end,
  RawInline = function(e) return raw_html(e, nil, pandoc.LineBreak()) end,
  Math = function(e) check_math(e.text) end,
  Link = function(e)
    local target = e.target
    if target:match('^https?://') or target:match('^mailto:') or target:match('^#') then
      return pandoc.Link(e.content, target, '')
    end
    if target:match('^%a[%w+.-]*:') then reject('link scheme is not supported: ' .. target:sub(1, 60)) end
    return e.content
  end,
  Image = function(e)
    if e.src:match('^%a[%w+.-]*:') or e.src:match('^//') then reject('external images are not supported: ' .. e.src:sub(1, 80)) end
    if e.src:match('^[/\\]') then reject('absolute image paths are not supported: ' .. e.src) end
    return image_size(e)
  end,
  Span = without_attributes,
  Div = without_attributes,
  Header = without_attributes,
  Code = without_attributes,
  CodeBlock = code_block,
  Table = plain_table,
  Figure = without_attributes,
  Meta = function(meta)
    local kept = {}
    for key, value in pairs(meta) do if META[key] then
      reject_images(value)
      kept[key] = value
    end end
    if kept.lang then kept.lang = pandoc.utils.stringify(kept.lang) end
    return pandoc.Meta(kept)
  end,
} }
