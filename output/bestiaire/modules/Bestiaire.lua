-- Module:Bestiaire — rendu dynamique des tableaux de Boss et Donjons
local p = {}
local data = mw.loadData('Module:Bestiaire/data')

local CAT_LABELS = {
    donjon = 'Boss de Donjon',
    donjon_cache = 'Boss de Donjon Caché',
    terrain = 'Boss de Terrain',
    miniboss = 'Mini-Boss',
    quete = 'Boss de Quête',
    event = "Boss d'Événement",
}

local function fmt_lv(b)
    if b.lv_min == b.lv_max then
        return tostring(b.lv_min)
    end
    return tostring(b.lv_min) .. '–' .. tostring(b.lv_max)
end

-- {{#invoke:Bestiaire|boss|cat=donjon}} (cat optionnel : donjon, donjon_cache, terrain, miniboss, quete, event, ou vide = tous)
function p.boss(frame)
    local args = frame.args or {}
    local filter_cat = args.cat or args[1] or ''
    local filter_set = nil
    if filter_cat ~= '' then
        filter_set = {}
        for part in mw.text.gsplit(filter_cat, ',', true) do
            filter_set[mw.text.trim(part)] = true
        end
    end

    local out = {
        '{| class="article-table sortable" style="width:100%; font-size:95%;"',
        '! Niv. !! Nom !! Zone / Donjon !! Race !! Catégorie'
    }

    local count = 0
    for _, b in ipairs(data.boss) do
        if not filter_set or filter_set[b.cat] then
            count = count + 1
            local sort_lv = string.format('%04d', b.lv_min)
            out[#out + 1] = '|-'
            out[#out + 1] = '| data-sort-value="' .. sort_lv .. '" style="text-align:center;" | ' .. fmt_lv(b)
                .. ' || \'\'\'' .. b.nom .. '\'\'\''
                .. ' || ' .. b.loc
                .. ' || ' .. b.race
                .. ' || ' .. (CAT_LABELS[b.cat] or b.cat)
        end
    end

    if count == 0 then
        out[#out + 1] = '|-'
        out[#out + 1] = '| colspan="5" style="text-align:center;" | Aucun boss répertorié dans cette catégorie.'
    end

    out[#out + 1] = '|}'
    return table.concat(out, '\n')
end

-- {{#invoke:Bestiaire|donjons}}
function p.donjons(frame)
    local out = {
        '{| class="article-table sortable" style="width:100%; font-size:93%;"',
        '! Donjon / Instance !! Type !! Accès / Prérequis !! Niveaux des monstres !! Siège (UTC) & Bienfait !! Boss principaux'
    }

    for _, d in ipairs(data.donjons) do
        local sort_lv = string.format('%04d', d.lv_min)
        local lv_txt = (d.lv_min == d.lv_max) and tostring(d.lv_min) or (tostring(d.lv_min) .. '–' .. tostring(d.lv_max))
        local acces = d.acces or '—'
        local siege = d.siege or '—'
        out[#out + 1] = '|-'
        out[#out + 1] = '| ' .. d.nom
            .. ' || ' .. d.dtype
            .. ' || ' .. acces
            .. ' || data-sort-value="' .. sort_lv .. '" style="text-align:center;" | ' .. lv_txt
            .. ' || ' .. siege
            .. ' || ' .. d.boss
    end

    out[#out + 1] = '|}'
    return table.concat(out, '\n')
end

return p
