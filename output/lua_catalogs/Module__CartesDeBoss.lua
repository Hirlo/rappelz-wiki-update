-- Module:CartesDeBoss — Rendu dynamique du tableau des Cartes de Boss
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:CartesDeBoss/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%;"',
        '! style="width:15%;" | Carte !! style="width:6%;" | Niv. !! style="width:44%;" | Effets !! style="width:8%;" | Qté coll. !! style="width:27%;" | Effet de la collection',
    }
    for _, r in ipairs(rows) do
        local anc = (r.a and r.a ~= "") and ('<span id="' .. r.a .. '"></span>') or ""
        local ic = (r.ic and r.ic ~= "") and ("[[Fichier:" .. r.ic .. "|frameless|48px]]<br>") or ""
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. anc .. ic .. "'''" .. r.n .. "'''"
            .. ' || data-sort-value="' .. r.ls .. '" style="text-align:center;" | ' .. r.lv
            .. " || " .. r.eff
            .. ' || style="text-align:center;" | ' .. r.q
            .. " || " .. r.col
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
