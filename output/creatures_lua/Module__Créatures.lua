-- Module:Créatures — Statistiques et tableaux de compétences uniformisés des familiers
local p = {}

local RARITY_ORDER = {
    ["Basique"] = 1, ["Commun"] = 2, ["Commun-rare"] = 3,
    ["Rare"] = 4, ["Légendaire"] = 5, ["Unique"] = 6, ["Épique"] = 7,
}

local function findCreature(name)
    local data = mw.loadData("Module:Créatures/data")
    local target = mw.ustring.lower(mw.text.trim(name or ""))
    for _, c in ipairs(data) do
        if mw.ustring.lower(c.page) == target then
            return c
        end
    end
    return nil
end

-- {{#invoke:Créatures|stats|La Tortue}}
function p.stats(frame)
    local name = frame.args[1] or mw.title.getCurrentTitle().text
    local c = findCreature(name)
    if not c then
        return "''Données de statistiques introuvables pour « " .. name .. " ».''"
    end
    local out = {
        '{| class="wikitable" style="width:100%; text-align:center;"',
        '! Évolution !! style="text-align:left;" | Nom !! Force !! Vitalité !! Dextérité !! Agilité !! Intelligence !! Sagesse !! Chance !! Total',
    }
    for _, ev in ipairs(c.evos) do
        local s = ev.st
        table.insert(out, "|-")
        table.insert(out,
            "| Évo " .. ev.evo
            .. ' || style="text-align:left;" | ' .. "'''" .. ev.n .. "'''"
            .. " || " .. s.str .. " || " .. s.vit .. " || " .. s.dex .. " || " .. s.agi
            .. " || " .. s.int .. " || " .. s.men .. " || " .. s.luk
            .. " || '''" .. s.tot .. "'''"
        )
    end
    table.insert(out, "|}")
    table.insert(out, "''Bonus de stadage sur les statistiques (voir [[Combinaisons de familiers]]) : S1 : +3 % • S2 : +6 % • S3 : +10 % • S4 : +14 % • S5 : +20 %. Voir aussi [[Stats de base des familiers]].''")
    return table.concat(out, "\n")
end

local function renderSkillChip(entry, skDict)
    local sid, mx, enh = entry[2], entry[3], entry[4]
    local s = skDict[sid]
    if not s then return "" end
    local parts = {}
    if s.ic ~= "" then
        table.insert(parts, "[[Fichier:" .. s.ic .. "|26px|link=" .. s.n .. "]]")
    end
    table.insert(parts, "[[" .. s.n .. "]]")
    if mx and mx > 1 then
        table.insert(parts, '<span class="rz-skill-meta">(Niv. ' .. mx .. ")</span>")
    end
    if enh and enh > 0 then
        table.insert(parts, '<span class="rz-skill-stage">S' .. enh .. "</span>")
    end

    -- Hover tooltip content
    local tipParts = { '<span class="rz-skill-tip-title">' .. s.n .. (s.p == 1 and " (Passif)" or " (Actif)") .. "</span>" }
    if s.d ~= "" then
        table.insert(tipParts, mw.text.nowiki(s.d))
    end
    local meta = {}
    if mx and mx > 0 then table.insert(meta, "Niv. max : " .. mx) end
    if enh and enh > 0 then table.insert(meta, "Stade requis : S" .. enh) end
    if s.ct ~= "" then table.insert(meta, "Incant. : " .. s.ct) end
    if s.cd ~= "" then table.insert(meta, "Recharge : " .. s.cd) end
    if #meta > 0 then
        table.insert(tipParts, '<span class="rz-skill-tip-meta">' .. table.concat(meta, " • ") .. "</span>")
    end
    table.insert(parts, '<span class="rz-skill-tip">' .. table.concat(tipParts, "") .. "</span>")
    return '<span class="rz-skill-item">' .. table.concat(parts, " ") .. "</span>"
end

-- {{#invoke:Créatures|competences|La Tortue}}
function p.competences(frame)
    local name = frame.args[1] or mw.title.getCurrentTitle().text
    local c = findCreature(name)
    if not c then
        return "''Arbre de compétences introuvable pour « " .. name .. " ».''"
    end
    local skDict = mw.loadData("Module:Créatures/skills")
    local out = {
        "''Passez la souris sur une compétence pour afficher son effet, ou cliquez sur son nom pour ouvrir sa fiche détaillée.''",
        "",
    }
    for _, ev in ipairs(c.evos) do
        local hasSkills = false
        for _ in ipairs(ev.sk) do hasSkills = true break end
        if hasSkills then
            table.insert(out, "=== Évolution " .. ev.evo .. " — " .. ev.n .. " ===")
            table.insert(out, '{| class="wikitable rz-skills-table" style="width:100%;"')
            table.insert(out, '! style="width:9%; text-align:center;" | Niv. requis !! style="width:45%;" | Actif !! style="width:46%;" | Passif')

            local levels = {}
            local byLv = {}
            for _, entry in ipairs(ev.sk) do
                local lv = entry[1]
                local s = skDict[entry[2]]
                if s then
                    if not byLv[lv] then
                        byLv[lv] = { act = {}, pas = {} }
                        table.insert(levels, lv)
                    end
                    local chip = renderSkillChip(entry, skDict)
                    if s.p == 1 then
                        table.insert(byLv[lv].pas, chip)
                    else
                        table.insert(byLv[lv].act, chip)
                    end
                end
            end
            table.sort(levels)
            for _, lv in ipairs(levels) do
                table.insert(out, "|-")
                table.insert(out,
                    '| style="text-align:center; font-weight:bold;" | ' .. lv
                    .. " || " .. table.concat(byLv[lv].act, " ")
                    .. " || " .. table.concat(byLv[lv].pas, " ")
                )
            end
            table.insert(out, "|}")
            table.insert(out, "")
        end
    end
    return table.concat(out, "\n")
end

-- {{#invoke:Créatures|comparatif|evo=3}}
function p.comparatif(frame)
    local evoIdx = tonumber(frame.args.evo or frame.args[1] or "3") or 3
    local data = mw.loadData("Module:Créatures/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%; text-align:center;"',
        '! style="text-align:left;" | Familier !! Rareté !! style="text-align:left;" | Nom (Évo ' .. evoIdx .. ') !! Force !! Vitalité !! Dextérité !! Agilité !! Intelligence !! Sagesse !! Chance !! Total',
    }
    for _, c in ipairs(data) do
        local ev = c.evos[evoIdx]
        if ev then
            local s = ev.st
            local rOrder = RARITY_ORDER[c.r] or 9
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:left;" | [[' .. c.page .. "]]"
                .. ' || data-sort-value="' .. rOrder .. '" | ' .. c.r
                .. ' || style="text-align:left;" | ' .. ev.n
                .. " || " .. s.str .. " || " .. s.vit .. " || " .. s.dex .. " || " .. s.agi
                .. " || " .. s.int .. " || " .. s.men .. " || " .. s.luk
                .. " || '''" .. s.tot .. "'''"
            )
        end
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
