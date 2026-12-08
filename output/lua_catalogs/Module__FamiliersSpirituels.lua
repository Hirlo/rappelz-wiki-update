-- Module:FamiliersSpirituels — Rendu dynamique des 182 groupes de compétences aléatoires avec icônes et infobulles
local p = {}

function p.render(frame)
    local groups = mw.loadData("Module:FamiliersSpirituels/data")
    local skills = mw.loadData("Module:Créatures/skills")
    local byName = {}
    for _, sk in pairs(skills) do
        if sk.n and sk.n ~= "" and not byName[sk.n] then
            byName[sk.n] = sk
        end
    end
    local cnt = 0
    for _ in ipairs(groups) do cnt = cnt + 1 end
    local out = {
        "Les '''familiers spirituels''' (apprivoisés avec des cartes d'âme : Combat rapproché, Distance, Magie, Soins, Défense) reçoivent aléatoirement leurs compétences parmi des groupes prédéfinis. Cette page recense les '''" .. cnt .. " groupes de compétences aléatoires''' possibles.",
        "",
        "Voir aussi : [[Index des Compétences de Familiers]] | [[Liste des Unités de Familiers]] | [[Stadage]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! style="width:10%;" | Groupe !! style="width:8%;" | Nb !! style="width:82%;" | Compétences possibles',
    }
    for _, g in ipairs(groups) do
        local items = {}
        for _, nm in ipairs(g.s) do
            local sk = byName[nm]
            local ic = (sk and sk.ic and sk.ic ~= "") and ("[[Fichier:" .. sk.ic .. "|20px|link=" .. nm .. "]] ") or ""
            if sk and sk.d and sk.d ~= "" then
                table.insert(items, '<span class="rz-skill-item">' .. ic .. '[[' .. nm .. ']]<span class="rz-skill-tip">' .. sk.d .. '</span></span>')
            else
                table.insert(items, ic .. '[[' .. nm .. ']]')
            end
        end
        table.insert(out, "|-")
        table.insert(out, '| style="text-align:center;" | ' .. g.id .. ' || style="text-align:center;" | ' .. #g.s .. ' || ' .. table.concat(items, " · "))
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
