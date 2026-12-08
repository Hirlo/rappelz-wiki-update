local p = {}
local data = mw.loadData("Module:PNJ/data")

local function makeMapLinks(row)
    local id = row[1]
    local cityMap = row[8]
    local onWorld = row[9]
    local links = {}
    if cityMap ~= "" then
        local url = tostring(mw.uri.fullUrl(cityMap, { marker = tostring(id) }))
        local label = cityMap:gsub("^Carte:", "")
        table.insert(links, "[" .. url .. " 📍 " .. label .. "]")
    end
    if onWorld == 1 then
        local url = tostring(mw.uri.fullUrl("Carte:Monde de Rappelz", { marker = tostring(id) }))
        local label = (cityMap ~= "") and "Monde" or "📍 Carte du monde"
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
    table.insert(out, '! style="width:20%;" | Nom !! style="width:20%;" | Service / Titre !! style="width:16%;" | Catégorie !! style="width:18%;" | Zone / Ville !! style="width:11%;" | Coordonnées !! class="unsortable" style="width:15%;" | Localisation')
    for _, row in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| '''%s''' || %s || %s || %s || <code>%d, %d</code> || %s",
            row[2], row[3], row[4], row[5], row[6], row[7], makeMapLinks(row)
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
        if catFilter ~= "" and row[4] ~= catFilter then
            ok = false
        end
        if zoneFilter ~= "" and not string.find(string.lower(row[5]), string.lower(zoneFilter), 1, true) then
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
        if string.find(string.lower(row[5]), zl, 1, true) then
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
        if row[8] == target then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette carte.''"
    end
    return renderTable(rows)
end

return p
