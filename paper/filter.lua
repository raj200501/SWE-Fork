-- Tables become plain tabulars with a caption on top; figures span the text width.
local function latex(blocks)
  local text = pandoc.write(pandoc.Pandoc(blocks), 'latex', { cite_method = 'natbib' })
  return (text:gsub('%s+$', ''):gsub('\n+', ' '))
end

local function longest(rows, column)
  local most = 0
  for _, row in ipairs(rows) do
    most = math.max(most, #pandoc.utils.stringify(row.cells[column].contents))
  end
  return most
end

function Table(tbl)
  local head, body = tbl.head.rows, tbl.bodies[1].body
  local all = {}
  for _, row in ipairs(head) do all[#all + 1] = row end
  for _, row in ipairs(body) do all[#all + 1] = row end
  -- Long left-aligned text columns wrap and share the width; the others take what they need.
  -- If a table would be wider than the page, all its left-aligned columns and long heads wrap.
  local widest = 0
  for i in ipairs(tbl.colspecs) do widest = widest + longest(all, i) + 2 end
  local crowded = widest > 115
  local wrap, total, fixed = {}, 0, 0
  for i, spec in ipairs(tbl.colspecs) do
    local size = longest(all, i)
    if spec[1] == 'AlignLeft' and (size > 30 or crowded) then
      wrap[i] = math.sqrt(size)
      total = total + wrap[i]
    else
      fixed = fixed + size + 2
    end
  end
  local free = math.max(0.3, 1 - fixed * 0.0098 - 0.02 * #tbl.colspecs)
  local letters = { AlignLeft = 'l', AlignRight = 'r', AlignCenter = 'c', AlignDefault = 'l' }
  local spec = ''
  for i, column in ipairs(tbl.colspecs) do
    spec = spec .. (wrap[i] and string.format('>{\\raggedright\\arraybackslash}p{%.3f\\linewidth}', free * wrap[i] / total)
                    or letters[column[1]])
  end
  local function line(row)
    local cells = {}
    for i, cell in ipairs(row.cells) do cells[i] = latex(cell.contents) end
    return table.concat(cells, ' & ') .. ' \\\\'
  end
  local out = { '\\begin{table}[tb]', crowded and '\\centering\\footnotesize' or '\\centering\\small' }
  if #tbl.caption.long > 0 then out[#out + 1] = '\\caption{' .. latex(tbl.caption.long) .. '}' end
  out[#out + 1] = '\\begin{tabular}{@{}' .. spec .. '@{}}'
  out[#out + 1] = '\\toprule'
  for _, row in ipairs(head) do out[#out + 1] = line(row) end
  out[#out + 1] = '\\midrule'
  for _, row in ipairs(body) do out[#out + 1] = line(row) end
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
