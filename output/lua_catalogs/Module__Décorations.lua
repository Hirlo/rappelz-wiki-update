-- Module:Décorations — Rendu dynamique du catalogue des décorations et costumes
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:Décorations/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Emplacement !! Nom !! Statistiques',
    }
    for _, r in ipairs(rows) do
        local ic = (r.ic and r.ic ~= "") and ("[[Fichier:" .. r.ic .. "|frameless|32px|link=]]") or ""
        table.insert(out, "|-")
        table.insert(out, '| style="text-align:center;" | ' .. ic .. " || " .. r.s .. " || " .. r.n .. " || " .. r.st)
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
