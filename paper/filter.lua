-- Tables become plain tabulars with a caption on top, and figures span the text width.
-- A table that is taller than a page becomes a longtable, which may break anywhere.
local PAGE = 50  -- Lines of small print that fit on a page together with a caption.
local place = 'tbp'  -- Where a table may stand. In the appendix also right below the words that introduce it.

local function latex(blocks)
  local text = pandoc.write(pandoc.Pandoc(blocks), 'latex', { cite_method = 'natbib' })
  return (text:gsub('%s+$', ''):gsub('\n+', ' '))
end

-- Letters in a cell as printed. A citation is raw LaTeX at this point and prints about 20 of them. Code is wider.
local function letters(cell)
  local count = utf8.len(pandoc.utils.stringify(cell.contents))
  cell.contents:walk({
    RawInline = function(raw) if raw.text:match('^\\cite') then count = count + 20 end end,
    Code = function(code) count = count + utf8.len(code.text) // 4 end })
  return count
end

local function has_spaces(rows, column)
  for _, row in ipairs(rows) do
    if pandoc.utils.stringify(row.cells[column].contents):find(' ') then return true end
  end
  return false
end

local function longest(rows, column)
  local most = 0
  for _, row in ipairs(rows) do most = math.max(most, letters(row.cells[column])) end
  return most
end

-- Breaks a heading into lines of at most `width` letters, if no word is longer.
local function lines_of(text, width)
  local lines, now = {}, nil
  for word in text:gmatch('%S+') do
    if now and utf8.len(now) + 1 + utf8.len(word) > width then
      lines[#lines + 1] = now
      now = word
    else
      now = now and now .. ' ' .. word or word
    end
  end
  lines[#lines + 1] = now
  return lines
end

-- The longest word of a heading, or the longest cell below it: as narrow as the column can be.
local function narrowest(text, body_width)
  for word in text:gmatch('%S+') do body_width = math.max(body_width, utf8.len(word)) end
  return body_width
end

-- Width of a digit and of the gap between two columns, as shares of the text width, in normal and in small print.
local NORMAL, SMALL = { digit = 0.0098, gap = 0.026 }, { digit = 0.0088, gap = 0.0174 }

function RawBlock(raw)
  if raw.text:find('\\appendix', 1, true) then place = 'htbp' end
end

function Table(tbl)
  local head, body = tbl.head.rows[1], tbl.bodies[1].body
  local titles, size, natural = {}, {}, 0
  for i in ipairs(tbl.colspecs) do
    titles[i] = pandoc.utils.stringify(head.cells[i].contents)
    size[i] = longest(body, i)
    natural = natural + math.max(size[i], utf8.len(titles[i])) * NORMAL.digit + NORMAL.gap
  end
  local crowded = natural > 1
  local print = crowded and SMALL or NORMAL

  -- Left columns with more letters than `limit` wrap and share what the others leave.
  local function plan(limit)
    local wrap, total, free = {}, 0, 1
    for i, column in ipairs(tbl.colspecs) do
      if column[1] == 'AlignLeft' and size[i] > limit and has_spaces(body, i) then
        wrap[i] = math.sqrt(size[i])
        total = total + wrap[i]
        free = free - print.gap
      else
        local width = crowded and narrowest(titles[i], size[i]) or math.max(size[i], utf8.len(titles[i]))
        free = free - width * print.digit - print.gap
      end
    end
    return wrap, total, free
  end
  local wrap, total, free = plan(30)
  if total == 0 and free < -0.05 or total > 0 and free < 0.3 then wrap, total, free = plan(0) end
  free = math.max(free, 0.3)

  local align = { AlignLeft = 'l', AlignRight = 'r', AlignCenter = 'c', AlignDefault = 'l' }
  local spec = ''
  for i, column in ipairs(tbl.colspecs) do
    if wrap[i] then
      spec = spec .. string.format('>{\\raggedright\\arraybackslash}p{%.3f\\linewidth}', free * wrap[i] / total)
      titles[i] = '\\parbox[b]{\\linewidth}{\\raggedright ' .. latex(head.cells[i].contents) .. '}'
    else
      spec = spec .. align[column[1]]
      local lines = crowded and lines_of(titles[i], narrowest(titles[i], size[i])) or { titles[i] }
      for n, line in ipairs(lines) do lines[n] = latex({ pandoc.Plain({ pandoc.Str(line) }) }) end
      titles[i] = #lines == 1 and lines[1]
        or '\\begin{tabular}[b]{@{}' .. align[column[1]] .. '@{}}' .. table.concat(lines, '\\\\') .. '\\end{tabular}'
    end
  end
  local rows, height = {}, 0
  for n, row in ipairs(body) do
    local cells, lines = {}, 1
    for i, cell in ipairs(row.cells) do
      cells[i] = latex(cell.contents)
      if wrap[i] then lines = math.max(lines, math.ceil(letters(cell) * print.digit / (free * wrap[i] / total))) end
    end
    -- Where cells have several lines, a little room shows where a row ends.
    if #cells > 1 and table.concat(cells, '', 2) == '' then  -- The heading of a group of rows.
      rows[n] = (n > 1 and '\\addlinespace[4pt]\n' or '') .. '\\multicolumn{' .. #cells .. '}{@{}l}{' .. cells[1] .. '} \\\\'
    else
      rows[n] = table.concat(cells, ' & ') .. ' \\\\' .. (total > 0 and '\\addlinespace[2pt]' or '')
    end
    height = height + lines + (total > 0 and 0.2 or 0)
  end
  local caption = '\\caption{' .. latex(tbl.caption.long) .. '}'
  local top = '\\toprule\n' .. table.concat(titles, ' & ') .. ' \\\\\n\\midrule'
  local font = crowded and '\\footnotesize\\setlength{\\tabcolsep}{4pt}' or '\\small'
  spec = '{@{}' .. spec .. '@{}}'
  local out
  if height > PAGE then
    out = { '{' .. font, '\\begin{longtable}' .. spec, caption .. ' \\\\', top, '\\endfirsthead', top, '\\endhead',
            '\\bottomrule', '\\endfoot', table.concat(rows, '\n'), '\\end{longtable}', '}' }
  else  -- The box only shrinks what is still a little too wide.
    out = { '\\begin{table}[' .. place .. ']', '\\centering' .. font, caption, '\\begin{adjustbox}{max width=\\linewidth}',
            '\\begin{tabular}' .. spec, top, table.concat(rows, '\n'), '\\bottomrule', '\\end{tabular}',
            '\\end{adjustbox}', '\\end{table}' }
  end
  return pandoc.RawBlock('latex', table.concat(out, '\n'))
end

function Figure(fig)
  local path
  fig:walk({ Image = function(image) path = image.src end })
  return pandoc.RawBlock('latex', table.concat({
    '\\begin{figure}[tbp]', '\\centering', '\\includegraphics[width=\\linewidth]{' .. path .. '}',
    '\\caption{' .. latex(fig.caption.long) .. '}', '\\end{figure}' }, '\n'))
end
