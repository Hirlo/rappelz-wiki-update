-- Module:Compétences — Fiches de compétences personnages et arbres de classes dynamiques
local p = {}

local function tlen(t)
    local n = 0
    for _ in ipairs(t) do n = n + 1 end
    return n
end

local function typeBadges(s)
    local b = {}
    if s.ta ~= "" then table.insert(b, '<span class="rz-badge">' .. s.ta .. "</span>") end
    if s.tm ~= "" then table.insert(b, '<span class="rz-badge">' .. s.tm .. "</span>") end
    if s.tb ~= "" then table.insert(b, '<span class="rz-badge">' .. s.tb .. "</span>") end
    return table.concat(b, " ")
end

local function formatDesc(ds)
    if not ds or ds == "" then return "" end
    local pre, rest = ds:match("^(.-)%[Sorts Disponibles%](.+)$")
    if pre and rest then
        local items = {}
        for sk in rest:gmatch("([^%(]+%(Compétence aléatoire%))") do
            local clean = mw.text.trim(sk)
            if clean ~= "" then
                table.insert(items, "* [[" .. clean .. "]]")
            end
        end
        if #items > 0 then
            return mw.text.trim(pre) .. "\n\n'''Sorts disponibles :'''\n" .. table.concat(items, "\n")
        end
    end
    return ds
end

local function fixClassName(j)
    if j == "MagicienduChaos" then return "Magicien du Chaos" end
    return j
end

local function timeToSec(num, unit)
    local u = mw.ustring.lower(mw.text.trim(unit or ""))
    if u == "s" or u == "sec" or u == "sec." then return num, true end
    if u == "min" or u == "m" then return num * 60, true end
    if u == "h" then return num * 3600, true end
    return num, false
end

local function fmtNum(val)
    return (math.abs(val - math.floor(val + 0.5)) < 1e-4) and tostring(math.floor(val + 0.5)) or string.format("%.2f", val):gsub("0+$", ""):gsub("%.$", "")
end

local function computeMaxVal(v1, inc, ml)
    if not v1 or v1 == "" or not ml or ml < 1 then return "" end
    local n1, u1 = v1:match("^%s*([%+%-]?%d+%.?%d*)%s*(.-)%s*$")
    if not n1 then return "" end
    local base = tonumber(n1)
    if not base then return "" end

    local step, u2 = 0, u1
    if inc and inc ~= "" then
        local ni, ui = inc:match("^%s*([%+%-]?%d+%.?%d*)%s*(.-)%s*$")
        if not ni then return "" end
        step = tonumber(ni) or 0
        if ui ~= "" then u2 = ui end
    end

    -- Handle mixed time units (e.g. 9.5min and -30s)
    local bSec, isT1 = timeToSec(base, u1)
    local sSec, isT2 = timeToSec(step, u2)
    if isT1 and (isT2 or step == 0) then
        local tot = bSec + (isT2 and sSec or 0) * (ml - 1)
        if tot < 0 then tot = 0 end
        if tot >= 3600 and tot % 3600 == 0 then return fmtNum(tot / 3600) .. "h" end
        if tot >= 60 then return fmtNum(tot / 60) .. "min" end
        return fmtNum(tot) .. "s"
    end

    -- Refuse incompatible units (e.g. % vs flat)
    if step ~= 0 and u1 ~= u2 then return "" end
    local val = base + step * (ml - 1)
    return fmtNum(val) .. u1
end

local function computeCard10(cardStr)
    if not cardStr or cardStr == "" then return "" end
    local pre, num, suf = cardStr:match("^(.-)([%+%-]?%d+%.?%d*)(.*)$")
    if not num then return "" end
    local n = tonumber(num)
    if not n or n == 0 then return "" end
    local val = n * 10
    local sign = (val > 0 and num:sub(1, 1) == "+") and "+" or ""
    local fmt = (math.abs(val - math.floor(val + 0.5)) < 1e-4) and tostring(math.floor(val + 0.5)) or string.format("%.2f", val):gsub("0+$", ""):gsub("%.$", "")
    return pre .. sign .. fmt .. suf
end

local function getClassMaxLv(s, classCtx)
    if not classCtx or classCtx == "" then return nil end
    local target = mw.ustring.lower(fixClassName(classCtx))
    for _, j in ipairs(s.jb) do
        if mw.ustring.lower(fixClassName(j.j)) == target then
            local maxL = 0
            for lv, v in ipairs(j.l) do
                if v and v ~= "" then maxL = lv end
            end
            if maxL > 0 then return maxL end
        end
    end
    return nil
end

local function renderCard(name, s, withLink, classCtx)
    local titleHtml = withLink and ("[[" .. name .. "]]") or name
    local icHtml = (s.ic ~= "") and ("[[Fichier:" .. s.ic .. "|36px|link=" .. name .. "]] ") or ""
    local globalMl = s.ml or 1
    local classMl = getClassMaxLv(s, classCtx)
    local ml = classMl or globalMl
    local out = {
        '<div id="' .. name .. '"></div>',
        '{| class="wikitable" style="width:100%; margin-bottom:10px;"',
        '|-',
        '! colspan="6" style="text-align:left; font-size:1.05em;" | ' .. icHtml .. "'''" .. titleHtml .. "''' " .. typeBadges(s),
    }

    -- Timing, max level & range row
    local lvLabel = "'''Niveau max :''' " .. ml
    if classMl and classMl ~= globalMl then
        lvLabel = "'''Niveau max (" .. fixClassName(classCtx) .. ") :''' " .. classMl .. " ''(global : " .. globalMl .. ")''"
    end
    local infos = { lvLabel }
    if s.ta ~= "passif" then
        if s.ca ~= "" then table.insert(infos, "'''Incantation :''' " .. s.ca) end
        if s.co ~= "" then table.insert(infos, "'''Recharge :''' " .. s.co) end
    end
    if s.du ~= "" then table.insert(infos, "'''Durée :''' " .. s.du) end
    if s.ti ~= "" then table.insert(infos, "'''Tick :''' " .. s.ti) end
    if s.rg ~= "" then table.insert(infos, "'''Portée :''' " .. s.rg .. " m") end
    table.insert(out, "|-")
    table.insert(out, '| colspan="6" | ' .. table.concat(infos, " &nbsp;•&nbsp; "))

    if s.ds ~= "" then
        table.insert(out, "|-")
        table.insert(out, '| colspan="6" | ' .. formatDesc(s.ds))
    end

    -- Prerequisites by class
    if tlen(s.jb) > 0 then
        local reqs = {}
        for _, j in ipairs(s.jb) do
            local jn = fixClassName(j.j)
            local txt = "[[" .. jn .. "]]"
            if j.p ~= "" then txt = txt .. " (" .. j.p .. ")" end
            table.insert(reqs, txt)
        end
        table.insert(out, "|-")
        table.insert(out, '| colspan="6" | ' .. "'''Classes :''' " .. table.concat(reqs, " • "))
    end

    -- Incremental summary (MP + fx1..fx6) with Niv. 1, Niv. max, Par carte & Carte +10
    local hasInc = (s.mm ~= "") or (tlen(s.fx) > 0)
    if hasInc then
        table.insert(out, "|-")
        table.insert(out, '! style="width:34%;" | Effet / Coût !! style="width:13%; text-align:center;" | Niv. 1 !! style="width:13%; text-align:center;" | Par niveau !! style="width:14%; text-align:center;" | Niv. max (' .. ml .. ') !! style="width:13%; text-align:center;" | Par carte !! style="width:13%; text-align:center;" | Carte +10')
        if s.mm ~= "" then
            local mpMax = (tlen(s.mv) >= ml and s.mv[ml] ~= "") and ("MP " .. s.mv[ml]) or ""
            table.insert(out, "|-")
            table.insert(out, '| Coût en [[MP]] || style="text-align:center;" | ' .. s.mm .. ' || style="text-align:center;" | ' .. s.mp .. ' || style="text-align:center;" | ' .. mpMax .. ' || style="text-align:center;" | ' .. s.mc .. ' || style="text-align:center;" | ' .. computeCard10(s.mc))
        end
        for idx, f in ipairs(s.fx) do
            local maxVal = ""
            if s.cu[idx] and s.cu[idx].v and s.cu[idx].v[ml] and s.cu[idx].v[ml] ~= "" then
                maxVal = s.cu[idx].v[ml]
            else
                maxVal = computeMaxVal(f[2], f[3], ml)
            end
            table.insert(out, "|-")
            table.insert(out, "| " .. f[1] .. ' || style="text-align:center;" | ' .. f[2] .. ' || style="text-align:center;" | ' .. f[3] .. ' || style="text-align:center; font-weight:bold;" | ' .. maxVal .. ' || style="text-align:center;" | ' .. f[4] .. ' || style="text-align:center; font-weight:bold;" | ' .. computeCard10(f[4]))
        end
    end

    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Compétences|fiche}} ou {{#invoke:Compétences|fiche|Vague de Lumière}}
function p.fiche(frame)
    local name = mw.text.trim(frame.args[1] or "")
    if name == "" then name = mw.title.getCurrentTitle().text end
    local data = mw.loadData("Module:Compétences/data")
    local s = data[name]
    if not s then
        return "''Compétence introuvable : « " .. name .. " ».''"
    end

    local out = { renderCard(name, s, false) }

    -- Cumulative level-by-level table
    local ml = s.ml or 1
    local hasJp = tlen(s.jp) > 0
    local hasMp = tlen(s.mv) > 0
    local hasCum = tlen(s.cu) > 0
    local hasJlv = false
    for _, j in ipairs(s.jb) do
        if tlen(j.l) > 0 then hasJlv = true break end
    end

    if ml > 0 and (hasJp or hasMp or hasCum or hasJlv) then
        table.insert(out, "")
        table.insert(out, "== Détails par niveau ==")
        table.insert(out, '{| class="wikitable" style="width:100%; text-align:center;"')
        local hdrs = { "Niv." }
        for _, j in ipairs(s.jb) do
            if tlen(j.l) > 0 then
                table.insert(hdrs, "CLv (" .. fixClassName(j.j) .. ")")
            end
        end
        if hasJp then table.insert(hdrs, "CP (JP)") end
        if hasMp then table.insert(hdrs, "[[MP]]") end
        for _, c in ipairs(s.cu) do
            local h = (c.h or ""):gsub(" / ([^%d])", "<br>%1")
            table.insert(hdrs, h)
        end
        table.insert(out, "! " .. table.concat(hdrs, " !! "))

        for lv = 1, ml do
            local row = { "'''" .. lv .. "'''" }
            for _, j in ipairs(s.jb) do
                if tlen(j.l) > 0 then
                    table.insert(row, j.l[lv] or "")
                end
            end
            if hasJp then table.insert(row, s.jp[lv] or "") end
            if hasMp then table.insert(row, s.mv[lv] or "") end
            for _, c in ipairs(s.cu) do
                table.insert(row, c.v[lv] or "")
            end
            table.insert(out, "|-")
            table.insert(out, "| " .. table.concat(row, " || "))
        end
        table.insert(out, "|}")
    end

    -- Automatic categories
    table.insert(out, "")
    table.insert(out, "[[Catégorie:Compétence]]")
    if s.ta == "passif" then
        table.insert(out, "[[Catégorie:Compétence passive]]")
    else
        table.insert(out, "[[Catégorie:Compétence active]]")
    end
    return table.concat(out, "\n")
end

-- {{#invoke:Compétences|arbre}} ou {{#invoke:Compétences|arbre|Templier}}
function p.arbre(frame)
    local cname = mw.text.trim(frame.args[1] or "")
    if cname == "" then cname = mw.title.getCurrentTitle().text end
    local arbres = mw.loadData("Module:Compétences/arbres")
    local data = mw.loadData("Module:Compétences/data")
    local a = arbres[cname]
    if not a then
        return "''Arbre de compétences introuvable pour « " .. cname .. " ».''"
    end

    -- Class evolution breadcrumb (e.g. Adepte -> Mage -> Sorcier -> Nécromancien)
    local trail = {}
    for i = 1, 4 do
        local jn = a.ch and a.ch[i]
        if jn and jn ~= "" and jn ~= "none" then
            local fixed = fixClassName(jn)
            if fixed == cname then
                table.insert(trail, "'''" .. fixed .. "'''")
            else
                table.insert(trail, "[[" .. fixed .. "]]")
            end
        end
    end

    local out = {}
    if #trail > 0 then
        table.insert(out, '<div style="padding:7px 12px; margin-bottom:10px; background:rgba(128,128,128,0.10); border:1px solid rgba(128,128,128,0.28); border-radius:6px; font-size:0.95em;">'
            .. "'''Évolution de classe :''' " .. table.concat(trail, " → ")
            .. ' &nbsp;·&nbsp; [[Classes|Toutes les classes]]</div>')
    end
    table.insert(out, "== Arbre de compétences — " .. cname .. " ==")
    table.insert(out, "''Cliquez sur une icône de l'arbre pour accéder directement à son résumé ci-dessous, ou cliquez sur son nom pour ouvrir sa fiche complète par niveau.''")
    table.insert(out, "")

    -- Clickable imagemap preserving the exact 5x9 grid coordinates
    if a.img ~= "" then
        local imap = { "Image:" .. a.img }
        local jobCoords = { {15,11,37,33}, {44,11,66,33}, {73,11,95,33}, {102,11,124,33} }
        for i = 1, 4 do
            local jn = a.ch[i]
            if jn and jn ~= "" and jn ~= "none" then
                local c = jobCoords[i]
                table.insert(imap, string.format("rect %d %d %d %d [[%s]]", c[1], c[2], c[3], c[4], jn))
            end
        end
        for _, cell in ipairs(a.g) do
            local col, row, sk = cell[1], cell[2], cell[3]
            local x1 = 27 + (col - 1) * 64
            local y1 = 46 + (row - 1) * 64
            table.insert(imap, string.format("rect %d %d %d %d [[#%s|%s]]", x1, y1, x1 + 33, y1 + 33, sk, sk))
        end
        table.insert(out, frame:extensionTag("imagemap", table.concat(imap, "\n")))
        table.insert(out, "")
    end

    -- Skill summary cards ordered by tree position
    table.insert(out, "=== Liste des compétences (" .. tlen(a.g) .. ") ===")
    for _, cell in ipairs(a.g) do
        local sk = cell[3]
        local s = data[sk]
        if s then
            table.insert(out, renderCard(sk, s, true, cname))
        end
    end

    return table.concat(out, "\n")
end

return p
