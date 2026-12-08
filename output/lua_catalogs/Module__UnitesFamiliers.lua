-- Module:UnitesFamiliers — Rendu dynamique de la Liste des Unités de Familiers
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:UnitesFamiliers/data")
    local out = {
        "Cette page recense l'ensemble des '''Unités de familiers''' (familiers classiques, uniques, épiques, reliques et esprits) de Rappelz.",
        "",
        "Voir aussi : [[Unités : Reliques et Esprits]] | [[Skill de famille]] | [[Liste des Compétences de Ceinture]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! style="width:22%;" | Compétence !! style="width:8%;" | Niv. Max !! style="width:10%;" | Incantation !! style="width:10%;" | Recharge !! style="width:46%;" | Description',
    }
    for _, r in ipairs(rows) do
        local ic = (r.ic and r.ic ~= "") and ("[[Fichier:" .. r.ic .. "|32px|link=" .. r.n .. "]]") or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. ic
            .. " || [[" .. r.n .. "]]"
            .. ' || style="text-align:center;" | ' .. r.ml
            .. ' || style="text-align:center;" | ' .. r.ct
            .. ' || style="text-align:center;" | ' .. r.cd
            .. " || " .. r.d
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
