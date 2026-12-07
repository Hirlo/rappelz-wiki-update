-- Module:Consommables — Rendu dynamique du catalogue des consommables
local p = {}

function p.render(frame)
    local sections = mw.loadData("Module:Consommables/data")
    local out = {}
    for _, sec in ipairs(sections) do
        local cnt = 0
        for _ in ipairs(sec.rows) do cnt = cnt + 1 end
        table.insert(out, "== " .. sec.s .. " (" .. cnt .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! style="width:5%;" | Icône !! style="width:24%;" | Nom !! style="width:8%;" | Niv. requis !! style="width:10%;" | Durée !! style="width:53%;" | Effet')
        for _, r in ipairs(sec.rows) do
            local ic = (r.i ~= "") and ("[[Fichier:" .. r.i .. "|frameless|34px]]") or ""
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. ic
                .. " || '''" .. r.n .. "'''"
                .. ' || data-sort-value="' .. r.ls .. '" style="text-align:center;" | ' .. r.l
                .. ' || style="text-align:center;" | ' .. r.d
                .. " || " .. r.e
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    return table.concat(out, "\n")
end

return p
