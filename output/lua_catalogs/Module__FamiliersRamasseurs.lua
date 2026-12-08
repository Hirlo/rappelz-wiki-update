-- Module:FamiliersRamasseurs — Rendu dynamique des familiers ramasseurs
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:FamiliersRamasseurs/data")
    local cnt = 0
    for _ in ipairs(rows) do cnt = cnt + 1 end
    local out = {
        "Les '''familiers ramasseurs''' (ou compagnons ramasseurs) ramassent automatiquement le butin (Rupys et objets) autour du personnage et peuvent octroyer divers bonus passifs. Cette page recense les '''" .. cnt .. " familiers ramasseurs''' du jeu.",
        "",
        "Voir aussi : [[Stadage]] | [[Table d'expérience des familiers]] | [[Les Cartes de Boss]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:5%;" | Icône !! style="width:28%;" | Nom !! style="width:67%;" | Description / Effet',
    }
    for _, r in ipairs(rows) do
        local ic = (r.ic and r.ic ~= "") and ("[[Fichier:" .. r.ic .. "|frameless|34px|link=]]") or ""
        table.insert(out, "|-")
        table.insert(out, '| style="text-align:center;" | ' .. ic .. " || '''" .. r.n .. "''' || " .. r.d)
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
