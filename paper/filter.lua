-- Tables become plain tabulars with a caption on top; figures span the text width.
local function latex(blocks)
  local text = pandoc.write(pandoc.Pandoc(blocks), 'latex', { cite_method = 'natbib' })
  return (text:gsub('%s+$', ''):gsub('\n+', ' '))
end

-- Letters in a cell as printed. A citation is raw LaTeX at this point and prints about 20 of them.
local function letters(cell)
  local count = utf8.len(pandoc.utils.stringify(cell.contents))
  cell.contents:walk({ RawInline = function(raw) if raw.text:match('^\\cite') then count = count + 20 end end })
  return count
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

function Table(tbl)
  local head, body = tbl.head.rows[1], tbl.bodies[1].body
  local size, widest = {}, 0
  for i in ipairs(tbl.colspecs) do
    size[i] = math.max(longest(body, i), letters(head.cells[i]))
    widest = widest + size[i] + 2
  end
  -- Long text columns wrap and share the width; the others take what they need. If a table
  -- would be wider than the page, all its text columns and the headings of all others wrap.
  local crowded = widest > 115
  local wrap, total, fixed, titles = {}, 0, 0, {}
  for i, column in ipairs(tbl.colspecs) do
    titles[i] = latex(head.cells[i].contents)
    if column[1] == 'AlignLeft' and (size[i] > 30 or crowded) then
      wrap[i] = math.sqrt(size[i])
      total = total + wrap[i]
    else
      if crowded then
        size[i] = math.max(longest(body, i), 9)
        local lines = lines_of(pandoc.utils.stringify(head.cells[i].contents), size[i])
        for n, line in ipairs(lines) do
          size[i] = math.max(size[i], utf8.len(line))
          lines[n] = latex({ pandoc.Plain({ pandoc.Str(line) }) })
        end
        titles[i] = '\\shortstack[r]{' .. table.concat(lines, '\\\\') .. '}'
      end
      fixed = fixed + size[i] + 2
    end
  end
  local free = math.max(0.3, 1 - fixed * (crowded and 0.0088 or 0.0098) - 0.02 * #tbl.colspecs)
  local align = { AlignLeft = 'l', AlignRight = 'r', AlignCenter = 'c', AlignDefault = 'l' }
  local spec = ''
  for i, column in ipairs(tbl.colspecs) do
    spec = spec .. (wrap[i] and string.format('>{\\raggedright\\arraybackslash}p{%.3f\\linewidth}', free * wrap[i] / total)
                    or align[column[1]])
  end
  local out = { '\\begin{table}[tb]', crowded and '\\centering\\footnotesize' or '\\centering\\small' }
  if #tbl.caption.long > 0 then out[#out + 1] = '\\caption{' .. latex(tbl.caption.long) .. '}' end
  out[#out + 1] = '\\begin{tabular}{@{}' .. spec .. '@{}}'
  out[#out + 1] = '\\toprule'
  out[#out + 1] = table.concat(titles, ' & ') .. ' \\\\'
  out[#out + 1] = '\\midrule'
  for _, row in ipairs(body) do
    local cells = {}
    for i, cell in ipairs(row.cells) do cells[i] = latex(cell.contents) end
    out[#out + 1] = table.concat(cells, ' & ') .. ' \\\\'
  end
  out[#out + 1] = '\\bottomrule'
  out[#out + 1] = '\\end{tabular}'
  out[#out + 1] = '\\end{table}'
  return pandoc.RawBlock('latex', table.concat(out, '\n'))
end

function Figure(fig)
  local path
  fig:walk({ Image = function(image) path = image.src end })
  return pandoc.RawBlock('latex', table.concat({
    '\\begin{figure}[tb]', '\\centering', '\\includegraphics[width=\\linewidth]{' .. path .. '}',
    '\\caption{' .. latex(fig.caption.long) .. '}', '\\end{figure}' }, '\n'))
end
