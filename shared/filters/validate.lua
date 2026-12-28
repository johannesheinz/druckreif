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
  end,
  Meta = function(meta)
    local kept = {}
    for key, value in pairs(meta) do if META[key] then kept[key] = value end end
    return pandoc.Meta(kept)
  end,
} }
