-- Module:Équipements — Génération dynamique des tableaux d'armes, armures, accessoires et sets
local p = {}

local function tlen(t)
    local n = 0
    for _ in ipairs(t) do n = n + 1 end
    return n
end

local function filterRows(data, cat)
    if not cat or cat == "" then return data end
    local res = {}
    for _, row in ipairs(data) do
        if row.cat == cat then table.insert(res, row) end
    end
    return res
end

local function iconCell(ic)
    if ic and ic ~= "" then
        return "[[Fichier:" .. ic .. "|frameless|32px|link=]]"
    end
    return ""
end

-- {{#invoke:Équipements|armes}} ou {{#invoke:Équipements|armes|Épées}}
function p.armes(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/armes")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des armes"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Type !! Nom !! Att.Phys !! Att.Mag !! Vit.Att !! Emplacements',
    }
    for _, w in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(w.ic)
            .. ' || style="text-align:center;" | R' .. w.r
            .. ' || style="text-align:center;" | ' .. w.lv
            .. ' || ' .. w.tp
            .. ' || ' .. w.n
            .. ' || style="text-align:right;" | ' .. w.pa
            .. ' || style="text-align:right;" | ' .. w.ma
            .. ' || style="text-align:right;" | ' .. w.as
            .. ' || style="text-align:center;" | ' .. w.sk
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|armures}} ou {{#invoke:Équipements|armures|Boucliers}}
function p.armures(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/armures")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des armures et pièces de défense"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Catégorie !! Nom !! Déf.Phys !! Déf.Mag !! Emplacements',
    }
    for _, a in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(a.ic)
            .. ' || style="text-align:center;" | R' .. a.r
            .. ' || style="text-align:center;" | ' .. a.lv
            .. ' || ' .. a.tp
            .. ' || ' .. a.n
            .. ' || style="text-align:right;" | ' .. a.pd
            .. ' || style="text-align:right;" | ' .. a.md
            .. ' || style="text-align:center;" | ' .. a.sk
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|accessoires}} ou {{#invoke:Équipements|accessoires|Bagues}}
function p.accessoires(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/accessoires")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des accessoires"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Type !! Nom !! Statistiques de base',
    }
    for _, a in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(a.ic)
            .. ' || style="text-align:center;" | R' .. a.r
            .. ' || style="text-align:center;" | ' .. a.lv
            .. ' || ' .. a.tp
            .. ' || ' .. a.n
            .. ' || ' .. a.st
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|sets}} ou {{#invoke:Équipements|sets|gear}} / {{#invoke:Équipements|sets|acc}}
function p.sets(frame)
    local mode = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/sets")
    local gear, acc = {}, {}
    for _, s in ipairs(data) do
        if s.kind == "gear" then table.insert(gear, s) else table.insert(acc, s) end
    end
    local out = {}
    local colors = {"#ebf0fa", "#d6e0f5"}
    local markX = 'style="background:#333333; color:#ffffff; text-align:center;" | x'

    if mode == "" or mode == "gear" then
        table.insert(out, "== Sets d'équipements — Armures & Armes (" .. #gear .. ") ==")
        table.insert(out, "''Légende : '''C*''' = Casque, '''A*''' = Armure, '''G*''' = Gants, '''B*''' = Bottes, '''Arme''' = Arme / Bouclier.''")
        table.insert(out, "")
        table.insert(out, '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"')
        table.insert(out, "|-")
        table.insert(out, '! rowspan="2" | Set || rowspan="2" | Niv. || rowspan="2" | Bonus || colspan="5" | Équipements requis')
        table.insert(out, "|-")
        table.insert(out, "! C* !! A* !! G* !! B* !! Arme")
        for i, s in ipairs(gear) do
            local bg = colors[((i - 1) % 2) + 1]
            local rspan = tlen(s.rows)
            for ri, row in ipairs(s.rows) do
                local cM = row.c and markX or ""
                local aM = row.a and markX or ""
                local gM = row.g and markX or ""
                local bM = row.b and markX or ""
                local wM = row.w and markX or ""
                table.insert(out, "|-")
                if ri == 1 then
                    table.insert(out,
                        '| rowspan="' .. rspan .. '" style="background:' .. bg .. ';" | \'\'\'' .. s.n .. '\'\'\''
                        .. ' || rowspan="' .. rspan .. '" style="text-align:center;" | ' .. s.lv
                        .. ' || ' .. row.bon
                        .. ' || ' .. cM .. ' || ' .. aM .. ' || ' .. gM .. ' || ' .. bM .. ' || ' .. wM
                    )
                else
                    table.insert(out, "| " .. row.bon .. " || " .. cM .. " || " .. aM .. " || " .. gM .. " || " .. bM .. " || " .. wM)
                end
            end
        end
        table.insert(out, "|}")
        if mode == "" then table.insert(out, "") end
    end

    if mode == "" or mode == "acc" then
        table.insert(out, "== Sets d'accessoires et bijoux (" .. #acc .. ") ==")
        table.insert(out, '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"')
        table.insert(out, "|-")
        table.insert(out, "! Set !! Niv. !! Pièces !! Bonus !! Accessoires du set")
        for i, s in ipairs(acc) do
            local bg = colors[((i - 1) % 2) + 1]
            local rspan = tlen(s.rows)
            for ri, row in ipairs(s.rows) do
                table.insert(out, "|-")
                if ri == 1 then
                    table.insert(out,
                        '| rowspan="' .. rspan .. '" style="background:' .. bg .. ';" | \'\'\'' .. s.n .. '\'\'\''
                        .. ' || rowspan="' .. rspan .. '" style="text-align:center;" | ' .. s.lv
                        .. ' || style="text-align:center;" | ' .. row.pc
                        .. ' || ' .. row.bon
                        .. ' || rowspan="' .. rspan .. '" | ' .. s.pcs
                    )
                else
                    table.insert(out, '| style="text-align:center;" | ' .. row.pc .. ' || ' .. row.bon)
                end
            end
        end
        table.insert(out, "|}")
    end

    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|legendaires}}
function p.legendaires(frame)
    local data = mw.loadData("Module:Équipements/legendaires")
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " armes légendaires''' (à effet spécial) de Rappelz, triables par type, rang, niveau ou statistiques.",
        "",
        "Voir aussi : [[Les armes]] | [[Armes]] | [[Les sets]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Type !! Nom !! Rang !! Niv. !! Att.Phys !! Att.Mag !! Effet spécial !! Stats bonus',
    }
    for _, w in ipairs(data) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(w.ic)
            .. " || " .. w.tp
            .. " || '''" .. w.n .. "'''"
            .. ' || data-sort-value="' .. w.r .. '" style="text-align:center;" | R' .. w.r
            .. ' || data-sort-value="' .. w.lv .. '" style="text-align:center;" | ' .. w.lv
            .. ' || style="text-align:right;" | ' .. w.pa
            .. ' || style="text-align:right;" | ' .. w.ma
            .. " || " .. w.eff
            .. " || " .. w.st
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|spallieres}}
function p.spallieres(frame)
    local data = mw.loadData("Module:Équipements/spallieres")
    local sacs, ailes = {}, {}
    for _, sp in ipairs(data) do
        if sp.cat == "ailes" then
            table.insert(ailes, sp)
        else
            table.insert(sacs, sp)
        end
    end
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " spallières, sacs et ailes dorsales''' de Rappelz avec leurs statistiques et effets spéciaux.",
        "",
        "Voir aussi : [[Décorations]] | [[Armures]] | [[Accessoires]]",
        "",
    }
    local function addTable(heading, rows)
        table.insert(out, "== " .. heading .. " (" .. tlen(rows) .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! class="unsortable" style="width:4%;" | Icône !! style="width:24%;" | Nom !! style="width:36%;" | Statistiques !! style="width:36%;" | Effet spécial')
        for _, sp in ipairs(rows) do
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. iconCell(sp.ic)
                .. " || '''" .. sp.n .. "'''"
                .. " || " .. sp.st
                .. " || " .. sp.eff
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    addTable("Spallières, sacs et armes dorsales", sacs)
    addTable("Ailes et plumes dorsales", ailes)
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|sacs}}
function p.sacs(frame)
    local data = mw.loadData("Module:Équipements/sacs")
    local inv, deco = {}, {}
    for _, s in ipairs(data) do
        if s.cat == "deco" then table.insert(deco, s) else table.insert(inv, s) end
    end
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " sacs''' de Rappelz (sacs d'inventaire augmentant le poids maximal et sacs décoratifs à statistiques).",
        "",
        "Voir aussi : [[Les spallières]] | [[Décorations]] | [[Accessoires]]",
        "",
    }
    local function addTable(heading, rows)
        table.insert(out, "== " .. heading .. " (" .. tlen(rows) .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! class="unsortable" style="width:4%;" | Icône !! style="width:28%;" | Nom !! style="width:14%;" | Poids max !! style="width:30%;" | Statistiques !! style="width:24%;" | Effet spécial')
        for _, s in ipairs(rows) do
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. iconCell(s.ic)
                .. " || '''" .. s.n .. "'''"
                .. ' || data-sort-value="' .. s.w .. '" style="text-align:center;" | +' .. s.w
                .. " || " .. s.st
                .. " || " .. s.eff
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    addTable("Sacs d'inventaire", inv)
    addTable("Sacs décoratifs à statistiques", deco)
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|emblemes}}
function p.emblemes(frame)
    local data = mw.loadData("Module:Équipements/emblemes")
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " emblèmes''' de Rappelz avec leurs statistiques et effets spéciaux.",
        "",
        "Voir aussi : [[Accessoires]] | [[Les spallières]] | [[Décorations]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! style="width:30%;" | Nom !! style="width:34%;" | Statistiques !! style="width:32%;" | Effet spécial',
    }
    for _, e in ipairs(data) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(e.ic)
            .. " || '''" .. e.n .. "'''"
            .. " || " .. e.st
            .. " || " .. e.eff
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
