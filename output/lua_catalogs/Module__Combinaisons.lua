-- Module:Combinaisons — Rendu dynamique des recettes de combinaison
local p = {}

function p.render(frame)
    local sections = mw.loadData("Module:Combinaisons/data")
    local out = {}
    for _, sec in ipairs(sections) do
        local cnt = 0
        for _ in ipairs(sec.rows) do cnt = cnt + 1 end
        table.insert(out, "== " .. sec.s .. " (" .. cnt .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, "! Résultat !! Taux !! Matériaux requis")
        for _, r in ipairs(sec.rows) do
            table.insert(out, "|-")
            table.insert(out, "| '''" .. r.r .. "''' || " .. 'style="text-align:center;" | ' .. r.t .. " || " .. r.m)
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    return table.concat(out, "\n")
end

return p
