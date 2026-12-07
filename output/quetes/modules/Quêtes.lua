-- Module:Quêtes — Génération dynamique des tableaux de quêtes à partir de Module:Quêtes/data
local p = {}
local data = mw.loadData("Module:Quêtes/data")

local function fmtNum(n)
    if not n or n <= 0 then return "—" end
    local s = tostring(math.floor(n))
    return s:reverse():gsub("(%d%d%d)", "%1 "):reverse():gsub("^ ", "")
end

-- Tableau léger (6 colonnes) pour la page principale [[Quêtes]]
function p.index(frame)
    local nData = 0
    for _ in ipairs(data) do nData = nData + 1 end
    local out = {}
    table.insert(out, "Cette table regroupe l'ensemble des '''" .. nData .. " quêtes''' du jeu. Cliquez sur une '''Série''' (ou sur [[Quêtes/Hors série|Hors série]]) pour accéder au tableau détaillé avec prérequis et récompenses.")
    table.insert(out, "")
    table.insert(out, '{| class="article-table sortable" style="width:100%;"')
    table.insert(out, "! Niveau !! Zone !! PNJ !! Série !! Titre !! Commentaire")
    for _, q in ipairs(data) do
        local lvStr = (q.lv and q.lv > 0) and tostring(q.lv) or "1"
        local serCell
        if q.s_page and q.s_page ~= "" then
            serCell = 'data-sort-value="' .. q.s_sort .. '" | [[' .. q.s_page .. '|' .. q.s_lbl .. ']]'
        else
            serCell = 'data-sort-value="zzz" | [[Quêtes/Hors série|Hors série]]'
        end
        table.insert(out, "|-")
        table.insert(out,
            '| data-sort-value="' .. tostring(q.lv or 0) .. '" style="text-align:center;" | ' .. lvStr
            .. ' || ' .. q.zone
            .. ' || ' .. q.npc
            .. ' || ' .. serCell
            .. " || '''" .. q.name .. "'''"
            .. ' || ' .. q.comm
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

local function renderFullTable(rows)
    local out = {}
    table.insert(out, '{| class="article-table sortable" style="width:100%;"')
    table.insert(out, "! Étape !! Niveau !! Zone !! PNJ !! Titre !! Prérequis !! Commentaire !! Exp !! CP !! R !! BP !! Récompense fixe !! Récompense au choix")
    for _, q in ipairs(rows) do
        local lvStr = (q.lv and q.lv > 0) and tostring(q.lv) or "1"
        local stepStr = (q.step and q.step > 0) and (tostring(q.step) .. "/" .. tostring(q.total)) or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| data-sort-value="' .. tostring(q.step or 999) .. '" style="text-align:center;" | ' .. stepStr
            .. ' || data-sort-value="' .. tostring(q.lv or 0) .. '" style="text-align:center;" | ' .. lvStr
            .. ' || ' .. q.zone
            .. ' || ' .. q.npc
            .. " || '''" .. q.name .. "'''"
            .. ' || ' .. q.pre
            .. ' || ' .. q.comm
            .. ' || data-sort-value="' .. tostring(q.exp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.exp)
            .. ' || data-sort-value="' .. tostring(q.cp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.cp)
            .. ' || data-sort-value="' .. tostring(q.r or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.r)
            .. ' || data-sort-value="' .. tostring(q.bp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.bp)
            .. ' || ' .. q.rfix
            .. ' || ' .. q.ropt
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- Tableau complet pour une série donnée : {{#invoke:Quêtes|serie|Nom de la série}}
function p.serie(frame)
    local target = mw.text.trim(frame.args[1] or "")
    local rows = {}
    for _, q in ipairs(data) do
        if q.s_name == target then
            table.insert(rows, q)
        end
    end
    table.sort(rows, function(a, b)
        if (a.step or 0) ~= (b.step or 0) then return (a.step or 0) < (b.step or 0) end
        if (a.lv or 0) ~= (b.lv or 0) then return (a.lv or 0) < (b.lv or 0) end
        return a.name < b.name
    end)
    if #rows == 0 then
        return "''Aucune quête trouvée pour la série « " .. target .. " ».''"
    end
    return "Cette série regroupe '''" .. #rows .. " quêtes'''. Retour à [[Quêtes]].\n\n" .. renderFullTable(rows)
end

-- Tableau complet pour les quêtes hors série : {{#invoke:Quêtes|hors_serie}}
function p.hors_serie(frame)
    local rows = {}
    for _, q in ipairs(data) do
        if not q.s_name or q.s_name == "" then
            table.insert(rows, q)
        end
    end
    table.sort(rows, function(a, b)
        if (a.lv or 0) ~= (b.lv or 0) then return (a.lv or 0) < (b.lv or 0) end
        return a.name < b.name
    end)
    return "Cette page regroupe les '''" .. #rows .. " quêtes indépendantes''' (non rattachées à une série). Retour à [[Quêtes]].\n\n" .. renderFullTable(rows)
end

return p
