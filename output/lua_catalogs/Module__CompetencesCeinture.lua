-- Module:CompetencesCeinture — Rendu dynamique de la Liste des Compétences de Ceinture
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:CompetencesCeinture/data")
    local out = {
        "Cette page recense l'ensemble des '''compétences de ceinture (Cartes de familiers)''' débloquées aux niveaux 40 et 90 par les créatures.",
        "",
        "Voir aussi : [[Ceintures]] | [[Liste des Unités de Familiers]] | [[Index des Compétences de Familiers]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! style="width:24%;" | Compétence !! style="width:8%;" | Niv. Max !! style="width:64%;" | Description',
    }
    for _, r in ipairs(rows) do
        local ic = (r.ic and r.ic ~= "") and ("[[Fichier:" .. r.ic .. "|32px|link=" .. r.n .. "]]") or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. ic
            .. " || [[" .. r.n .. "]]"
            .. ' || style="text-align:center;" | ' .. r.ml
            .. " || " .. r.d
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
