local p = {}
local data = mw.loadData("Module:PNJ/data")

local function tblLen(t)
    if not t then return 0 end
    local n = 0
    for _ in ipairs(t) do n = n + 1 end
    return n
end

local function fmtNum(n)
    local s = tostring(math.floor(tonumber(n) or 0))
    local rev = s:reverse():gsub("(%d%d%d)", "%1 "):reverse()
    return rev:gsub("^ ", "")
end

local function makeMapLinksIds(id, cityMap, onWorld)
    local links = {}
    if cityMap and cityMap ~= "" then
        local url = tostring(mw.uri.fullUrl(cityMap, { marker = tostring(id) }))
        local label = cityMap:gsub("^Carte:", "")
        table.insert(links, "[" .. url .. " 📍 " .. label .. "]")
    end
    if onWorld == 1 then
        local url = tostring(mw.uri.fullUrl("Carte:Monde de Rappelz", { marker = tostring(id) }))
        local label = (cityMap and cityMap ~= "") and "Monde" or "📍 Carte du monde"
        table.insert(links, "[" .. url .. " " .. label .. "]")
    end
    if #links == 0 then
        return "—"
    end
    return table.concat(links, " · ")
end

local function renderTable(rows)
    local out = {}
    table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
    table.insert(out, '! style="width:28%;" | Nom !! style="width:18%;" | Catégorie !! style="width:22%;" | Zone / Ville !! style="width:13%;" | Coordonnées !! class="unsortable" style="width:19%;" | Localisation')
    for _, row in ipairs(rows) do
        local pt = row[9] or row[2]
        local nameLink = "[[" .. pt .. "|" .. row[2] .. "]]"
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| '''%s''' || %s || %s || <code>%d, %d</code> || %s",
            nameLink, row[3], row[4], row[5], row[6], makeMapLinksIds(row[1], row[7], row[8])
        ))
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

function p.liste(frame)
    local catFilter = frame.args.cat or frame.args.categorie or ""
    local zoneFilter = frame.args.zone or ""
    local rows = {}
    for _, row in ipairs(data) do
        local ok = true
        if catFilter ~= "" and row[3] ~= catFilter then
            ok = false
        end
        if zoneFilter ~= "" and not string.find(string.lower(row[4]), string.lower(zoneFilter), 1, true) then
            ok = false
        end
        if ok then
            table.insert(rows, row)
        end
    end
    return renderTable(rows)
end

function p.zone(frame)
    local z = frame.args[1] or frame.args.zone or ""
    if z == "" then
        return "''Aucune zone spécifiée.''"
    end
    local rows = {}
    local zl = string.lower(z)
    for _, row in ipairs(data) do
        if string.find(string.lower(row[4]), zl, 1, true) then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette zone.''"
    end
    return renderTable(rows)
end

function p.carte(frame)
    local c = frame.args[1] or frame.args.carte or ""
    if c == "" then
        return "''Aucune carte spécifiée.''"
    end
    local target = c:match("^Carte:") and c or ("Carte:" .. c)
    local rows = {}
    for _, row in ipairs(data) do
        if row[7] == target then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette carte.''"
    end
    return renderTable(rows)
end

function p.fiche(frame)
    local nom = frame.args[1] or frame.args.nom or mw.title.getCurrentTitle().text
    local fiches = mw.loadData("Module:PNJ/fiches")
    local f = fiches[nom]
    if not f then
        return "''Aucune fiche PNJ trouvée pour « " .. nom .. " ».''"
    end

    local out = {}
    table.insert(out, string.format(
        "{| class=\"wikitable\" style=\"float:right; margin:0 0 1em 1.5em; width:300px;\"\n! colspan=\"2\" style=\"text-align:center;\" | %s\n|-\n! Service || %s\n|-\n! Catégorie || %s\n|-\n! Présences || %d\n|}",
        nom, f.srv, f.cat, tblLen(f.inst)
    ))

    table.insert(out, "'''" .. nom .. "''' est un PNJ (''" .. f.srv .. "'') répertorié dans [[Liste des PNJ]].")

    -- Localisations
    table.insert(out, "\n== Localisation ==")
    table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
    table.insert(out, '! Zone / Ville !! Coordonnées !! class="unsortable" | Carte interactive')
    for _, inst in ipairs(f.inst) do
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| %s || <code>%d, %d</code> || %s",
            inst[2], inst[3], inst[4], makeMapLinksIds(inst[1], inst[5], inst[6])
        ))
    end
    table.insert(out, "|}")

    -- Quêtes
    local quetesData = mw.loadData("Module:PNJ/quetes")
    local qs = quetesData[nom]
    local qCount = tblLen(qs)
    if qCount > 0 then
        table.insert(out, "\n== Quêtes proposées (" .. qCount .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! Quête !! Rôle !! Niv. min !! EXP !! CP !! Rupys !! Récompense')
        for _, q in ipairs(qs) do
            local titleTxt = q[1]
            if q[9] == 1 then
                titleTxt = titleTxt .. " ''(Répétable)''"
            end
            local rew = "—"
            if q[7] and q[7] ~= "" then
                rew = (q[8] > 1) and (tostring(q[8]) .. " × " .. q[7]) or q[7]
            end
            table.insert(out, "|-")
            table.insert(out, string.format(
                "| '''%s''' || %s || style=\"text-align:center;\" | %d || style=\"text-align:right;\" | %s || style=\"text-align:right;\" | %s || style=\"text-align:right;\" | %s || %s",
                titleTxt, q[2], q[3], fmtNum(q[4]), fmtNum(q[5]), fmtNum(q[6]), rew
            ))
        end
        table.insert(out, "|}")
    end

    -- Boutique
    local boutiquesData = mw.loadData("Module:PNJ/boutiques")
    local bs = boutiquesData[nom]
    local bCount = tblLen(bs)
    if bCount > 0 then
        table.insert(out, "\n== Objets vendus (" .. bCount .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! Objet !! Prix (Rupys)')
        for _, b in ipairs(bs) do
            table.insert(out, "|-")
            table.insert(out, string.format(
                "| '''%s''' || style=\"text-align:right;\" data-sort-value=\"%010d\" | %s",
                b[1], b[2], fmtNum(b[2])
            ))
        end
        table.insert(out, "|}")
    end

    -- Dialogues (repliés par défaut)
    local tCount = tblLen(f.texts)
    local mCount = tblLen(f.menus)
    if tCount > 0 or mCount > 0 then
        table.insert(out, "\n== Dialogues ==")
        table.insert(out, '<div class="mw-collapsible mw-collapsed" data-expandtext="Afficher les dialogues" data-collapsetext="Masquer les dialogues">')
        if tCount > 0 then
            for _, t in ipairs(f.texts) do
                table.insert(out, ": « ''" .. t:gsub("\n", "<br>") .. "'' »")
            end
        end
        if mCount > 0 then
            table.insert(out, "'''Options du menu :'''")
            for _, m in ipairs(f.menus) do
                table.insert(out, "* " .. m)
            end
        end
        table.insert(out, "</div>")
    end

    -- Anecdote / Origine communautaire
    if f.note and f.note ~= "" then
        table.insert(out, "\n== Anecdote / Origine ==")
        table.insert(out, f.note)
    end

    return table.concat(out, "\n")
end

return p
