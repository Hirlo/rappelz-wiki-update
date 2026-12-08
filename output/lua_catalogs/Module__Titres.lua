-- Module:Titres — Rendu dynamique de la liste complète des titres
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:Titres/data")
    local cnt = 0
    for _ in ipairs(rows) do cnt = cnt + 1 end
    local out = {
        "Cette page recense l'ensemble des '''" .. cnt .. " titres''' du jeu avec leurs conditions d'obtention et bonus de statistiques.",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Titre !! Condition d'acquisition !! For !! Vit !! Agi !! Dex !! Int !! Sag !! Chance !! Bonus",
    }
    for _, r in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            "| '''" .. r.t .. "'''"
            .. " || " .. r.c
            .. ' || style="text-align:center;" | ' .. r.f
            .. ' || style="text-align:center;" | ' .. r.v
            .. ' || style="text-align:center;" | ' .. r.a
            .. ' || style="text-align:center;" | ' .. r.d
            .. ' || style="text-align:center;" | ' .. r.i
            .. ' || style="text-align:center;" | ' .. r.s
            .. ' || style="text-align:center;" | ' .. r.ch
            .. " || " .. r.b
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
