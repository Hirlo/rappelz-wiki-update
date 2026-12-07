-- Module:Décorations — Rendu dynamique du catalogue des décorations et costumes
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:Décorations/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%;"',
        "! Emplacement !! Nom !! Statistiques",
    }
    for _, r in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out, "| " .. r.s .. " || " .. r.n .. " || " .. r.st)
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
