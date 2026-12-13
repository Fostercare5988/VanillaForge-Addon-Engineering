"""The Mail regressions on the shared game model (wowkit).

Mail 1.0.0 (2026-11-17), built from scratch. It is loaded from its TOC with
`## LoadSavedVariablesFirst`. The model here:

* A bag click as OctoWoW's ContainerFrame.lua:616 has it: on the Send tab a
  right-click puts the item in the client's one mail slot, Shift-right-click
  uses it; elsewhere a right-click uses it. `rightClickBag(bag, slot)`.
* The client's mail page, as FrameXML MailFrame.lua and MailFrame.xml have it
  (`.private/framexml`): the frames Mail touches, the edit boxes with their
  own scripts, and the client's MailFrame_OnEvent, InboxFrame_Update,
  SendMailFrame_Update, SendMailFrame_CanSend, SendMailFrame_Reset and
  SendMailRadioButton_OnClick, reduced to what Mail reads or changes. The
  client's frame is registered first, so it hears each event before Mail.
* The client's mail, as WoW.exe 1.12.1 does it (read 2026-12-10): one request
  at a time. While one waits for its answer, or with no mailbox open, a request
  does nothing (`dropped`, `droppedLetters`). `answer()` answers the oldest: the
  change and MAIL_INBOX_UPDATE, an error as UI_ERROR_MESSAGE, then the client is
  free and fires MAIL_FAILED. A list's answer fires MAIL_INBOX_UPDATE only.
  `SendMail` waits for `deliver()` (MAIL_SEND_SUCCESS, then MAIL_FAILED) or
  `refuse(err)`. InboxItemCanDelete is the client's rule: returned, a C.O.D.
  payment, not a player's, or carrying nothing; Delete asks only of those,
  Return only of the rest. Emptying an auction mail, a C.O.D. payment or a mail
  with no text (`bare`) makes the client delete it itself ("auto" in `log`,
  CLOSE_INBOX_ITEM first). CheckInbox fetches the list once a minute, sooner it
  fires MAIL_INBOX_UPDATE at once with the list the client has. `wire` lists
  every request, list and letter sent with the frame's clock, `inside` those sent
  inside an answer's events, `together` those sent inside one in which the client
  sent a request of its own, and `overlap` those sent while another was out.
  `answer(between)` and `deliver(between)` run `between` after the answer's
  events, before the next frame: a click in the frame the answer came.
* The server (`server`, newest first, as MaNGOS keeps it) and the client's list
  (`inbox`, its first LISTED mails, made again at each list's answer). An
  `expired` mail is left out of the next list and deleted unannounced: its answer
  is a MAIL_FAILED that changes nothing. `arrive(m)` brings new mail (on top):
  with the mailbox open the client fires nothing and asks about it as the
  mailbox closes. Taking an item into full bags gives ERR_INV_FULL.
* Unread mail, as WoW.exe 1.12.1 does it (read 2026-12-11): GetInboxText marks
  the mail read on the server and in the list, fires MAIL_INBOX_UPDATE at once,
  and asks for its text unless the client has it (`cached`, or no text: `bare`);
  the text comes, one more MAIL_INBOX_UPDATE, before the answer to the request
  after it. The server counts unread mail down only when one is read, as MaNGOS
  does (`unread`; UNVERIFIED for OctoWoW). HasNewMail is the server's answer to
  the client's question, asked at login and by `closeMailbox()` when a mail was
  read or came while the mailbox was open; MiniMapMailFrame shows it as FrameXML
  Minimap.xml does. `trace` lists the reads and requests in turn, `unreadGone`
  the mails removed unread.
* The open mail (FrameXML MailFrame.lua:263): closing it deletes a letter whose
  text was copied (`copied`) and that carries nothing.
* LockItem and UnlockItem fire ITEM_LOCK_CHANGED inside the call, as
  "### C_Item.LockItem(itemLocation)" documents and play showed (2026-11-17).
* Bags of items with GUIDs, as ClassicAPI documents C_Item (GetItemGUID,
  GetItemLocation, IsItemGUIDInInventory, GetItemID, GetItemIcon,
  GetStackCount, LockItem, UnlockItem, IsLocked, IsBound, GetItemData); a locked item cannot
  be picked up; GetCursorInfo gives "item", itemID, and C_Cursor.GetCursorItem
  the item's bag and slot. The client's one send slot refuses a soulbound item.
* `hooksecurefunc` runs the hook after the original ("## Hooks").

Not modelled: drawing and layout (the slot rows and the letter are seen in
play), the days left a read mail shows, and whether the client keeps a
picked-up item's GUID at its bag slot.
"""
from pathlib import Path
import os
import wowkit

ROOT = Path(os.environ["VANILLAFORGE_ADDON_ROOT"])

MOCK = r'''
CLASSIC_API_VERSION = 12100
-- The error handler: every error a guarded callback raises lands here (docs/api, xpcall).
luaErrors = {}
function geterrorhandler() return function(m) luaErrors[#luaErrors + 1] = m end end
hooked = {}
function hooksecurefunc(name, hook)
    hooked[name] = true
    local original = _G[name]
    _G[name] = function(...) local a, b, c = original(...); hook(...); return a, b, c end
end
function Widget:SetNormalTexture(t) self.normal = t end
function Widget:SetHitRectInsets(l, r, t, b) self.hitInsets = { l, r, t, b } end
-- Two fields, no table: the kit makes no garbage of its own (wowkit).
function Widget:HighlightText(a, b) self.highlightFrom, self.highlightTo = a or 0, b or -1 end
function Widget:SetFocus() self.focus = true end
function Widget:LockHighlight() self.locked = true end
function Widget:UnlockHighlight() self.locked = nil end
function Widget:IsOwned(f) return self.owner == f and 1 or nil end
function Widget:SetOwner(f) self.owner = f; self.lines = {} end
function Widget:AddLine(text) self.lines[#self.lines + 1] = text end
function Widget:GetRegions() return unpack(self.regions or {}) end
local function frame(kind, name, parent) local w = CreateFrame(kind, name, parent); return w end

-- Strings and numbers from the client (GlobalStrings.lua, MailFrame.lua).
INBOXITEMS_TO_DISPLAY, MAX_COD_AMOUNT, COPPER_PER_GOLD = 7, 10000, 10000
INBOX, EMPTY, ATTACHMENT_TEXT = "Inbox", "Empty", "Drag an item here to mail it"
AMOUNT_TO_SEND, COD_AMOUNT = "Amount to Send:", "C.O.D. Amount:"
SEND_MONEY_CONFIRMATION, ACCEPT, CANCEL = "Send money to %s?", "Accept", "Cancel"
AUCTION_SOLD_MAIL_SUBJECT = "Auction successful: %s"
AUCTION_REMOVED_MAIL_SUBJECT = "Auction cancelled: %s"
AUCTION_EXPIRED_MAIL_SUBJECT = "Auction expired: %s"
AUCTION_WON_MAIL_SUBJECT = "Auction won: %s"
AUCTION_OUTBID_MAIL_SUBJECT = "Outbid on %s"
ERR_INV_FULL, ERR_ITEM_MAX_COUNT = "Inventory is full.", "You can't carry any more of those items."
ERR_MAIL_TO_SELF, ERR_PLAYER_WRONG_FACTION = "You can't send mail to yourself.", "Target is unfriendly."
ERR_MAIL_TARGET_NOT_FOUND, ERR_MAIL_REACHED_CAP = "Cannot find mail recipient.", "That player's mailbox is full."
ERR_MAIL_DATABASE_ERROR = "Internal mail database error."
NORMAL_FONT_COLOR = { r = 1, g = 0.82, b = 0 }
UIPanelWindows = { MailFrame = { area = "left", pushable = 0 }, FriendsFrame = { area = "left", pushable = 1 } }
StaticPopupDialogs, popups = {}, {}
function StaticPopup_Show(which, a1) popups[#popups + 1] = which; shownPopup = which; popupArg = a1 end
function StaticPopup_Hide(which) if shownPopup == which then shownPopup = nil end; hiddenPopup = which end
function acceptPopup() local p = shownPopup; shownPopup = nil; StaticPopupDialogs[p].OnAccept() end
function MoneyFrame_Update(name, copper) postage = copper end
function PlaySound() end
function HideUIPanel(f) f:Hide() end
function UnitName() return "Claude" end
function GetRealmName() return "Y'Shaarj" end
function UnitFactionGroup() return "Horde" end
clock = 1800000000
function time() return clock end
money = 1000000
function GetMoney() return money end
function GetSendMailPrice() return 30 end
MoneyFrame_Update("SendMailCostMoneyFrame", GetSendMailPrice()) -- the cost frame's OnLoad (MailFrame.xml:764)
RED_FONT_COLOR, HIGHLIGHT_FONT_COLOR = { r = 1, g = 0.1, b = 0.1 }, { r = 1, g = 1, b = 1 }
-- Three numbers, no table: the kit makes no garbage of its own.
function SetMoneyFrameColor(name, r, g, b) postageRed = g < 1 end
shift = nil
function IsShiftKeyDown() return shift end
function IsControlKeyDown() end
function IsAltKeyDown() end
function IsModifierKeyDown() return shift end

-- The mail frames.
MailFrame = frame("Frame", "MailFrame"); MailFrame:Hide()
InboxFrame = frame("Frame", "InboxFrame", MailFrame); InboxFrame.pageNum = 1
OpenMailFrame = frame("Frame", "OpenMailFrame"); OpenMailFrame:Hide()
-- FrameXML MailFrame.lua:263: a letter whose text was copied, carrying nothing, is deleted as it closes.
function OpenMailFrame_OnHide()
    local id = InboxFrame.openMailID
    if not id then return end
    local _, _, _, _, money, _, _, item, _, _, copied = GetInboxHeaderInfo(id)
    if money == 0 and not item and copied then DeleteInboxItem(id) end
    InboxFrame.openMailID = 0
end
OpenMailFrame:SetScript("OnHide", function() OpenMailFrame_OnHide() end)
InboxTitleText = frame("FontString", "InboxTitleText", InboxFrame)
for i = 1, 7 do
    local row = frame("Frame", "MailItem" .. i, InboxFrame)
    local b = frame("CheckButton", "MailItem" .. i .. "Button", row)
    b:SetScript("OnClick", function() InboxFrame_OnClick(this.index) end)
    b:SetScript("OnEnter", function() InboxFrameItem_OnEnter() end)
    frame("Texture", "MailItem" .. i .. "ButtonIcon", b)
    frame("Frame", "MailItem" .. i .. "ExpireTime", row)
    frame("FontString", "MailItem" .. i .. "Sender", row)
    frame("FontString", "MailItem" .. i .. "Subject", row)
end
SendMailFrame = frame("Frame", "SendMailFrame", MailFrame); SendMailFrame:Hide()
local function edit(name)
    local e = frame("EditBox", name, SendMailFrame); e.text = ""
    return e
end
SendMailNameEditBox, SendMailSubjectEditBox = edit("SendMailNameEditBox"), edit("SendMailSubjectEditBox")
SendMailBodyEditBox = edit("SendMailBodyEditBox")
SendMailNameEditBox:SetScript("OnTabPressed", function() SendMailSubjectEditBox:SetFocus() end)
SendMailNameEditBox:SetScript("OnEnterPressed", function() SendMailSubjectEditBox:SetFocus() end)
SendMailNameEditBox:SetScript("OnEscapePressed", function() SendMailNameEditBox.focus = nil end)
SendMailNameEditBox:SetScript("OnChar", function() clientGuess = true end)
SendMailNameEditBox:SetScript("OnTextChanged", function() SendMailFrame_CanSend() end)
SendMailSubjectEditBox:SetScript("OnTextChanged", function() SendMailFrame_CanSend() end)
-- SetText fires OnTextChanged, as the client does.
local SetText = Widget.SetText
function Widget:SetText(text)
    local changed = self.kind == "EditBox" and self.text ~= text
    SetText(self, text)
    if changed then run(self, "OnTextChanged") end
end
function typeInto(box, text) box:SetText(text); run(box, "OnChar") end
SendMailScrollFrame = frame("ScrollFrame", "SendMailScrollFrame", SendMailFrame)
StationeryBackgroundLeft = frame("Texture", "StationeryBackgroundLeft", SendMailScrollFrame)
StationeryBackgroundRight = frame("Texture", "StationeryBackgroundRight", SendMailScrollFrame)
SendMailScrollFrame.regions = { StationeryBackgroundLeft, StationeryBackgroundRight,
    frame("Texture", nil, SendMailScrollFrame), frame("Texture", nil, SendMailScrollFrame) }
SendMailScrollChildFrame = frame("Frame", "SendMailScrollChildFrame", SendMailScrollFrame)
SendMailScrollChildFrame:SetScript("OnMouseUp", function() if CursorHasItem() then ClickSendMailItemButton() end end)
SendMailHorizontalBarLeft = frame("Texture", "SendMailHorizontalBarLeft", SendMailFrame)
SendMailPackageButton = frame("Button", "SendMailPackageButton", SendMailFrame)
SendMailPackageButtonCount = frame("FontString", "SendMailPackageButtonCount", SendMailPackageButton)
SendMailMoneyText = frame("FontString", "SendMailMoneyText", SendMailPackageButton)
SendMailPackageButton.regions = { frame("Texture", nil, SendMailPackageButton), SendMailMoneyText, SendMailPackageButtonCount }
SendMailMoney = frame("Frame", "SendMailMoney", SendMailPackageButton); SendMailMoney.copper = 0
function MoneyInputFrame_GetCopper(f) return f.copper end
function MoneyInputFrame_ResetMoney(f) f.copper = 0 end
SendMailSendMoneyButton = frame("CheckButton", "SendMailSendMoneyButton", SendMailPackageButton)
SendMailCODButton = frame("CheckButton", "SendMailCODButton", SendMailPackageButton)
SendMailCODButtonText = frame("FontString", "SendMailCODButtonText", SendMailCODButton)
SendMailMailButton = frame("Button", "SendMailMailButton", SendMailFrame)
SendMailMailButton:SetScript("OnClick", function() clientSend = true end)

function MailFrameTab_OnClick(tab)
    if tab == 1 then InboxFrame:Show(); SendMailFrame:Hide() else InboxFrame:Hide(); SendMailFrame:Show(); SendMailFrame_Update() end
end
function InboxFrame_OnClick(index) opened = index; InboxFrame.openMailID = index; OpenMailFrame:Show() end
function InboxFrameItem_OnEnter()
    GameTooltip:SetOwner(this)
    if this.hasItem then GameTooltip:AddLine("item of mail " .. this.index) end
end
function InboxFrame_Update()
    for i = 1, 7 do
        local b, index = _G["MailItem" .. i .. "Button"], (InboxFrame.pageNum - 1) * 7 + i
        local m = inbox[index]
        b.index, b.hasItem = index, m and m.item and 1
        b.money = m and (m.money or 0) > 0 and m.money or nil
        b.cod = m and (m.cod or 0) > 0 and m.cod or nil
    end
end
function SendMailRadioButton_OnClick(index)
    SendMailSendMoneyButton:SetChecked(index == 1); SendMailCODButton:SetChecked(index == 2)
    SendMailMoneyText:SetText(index == 1 and AMOUNT_TO_SEND or COD_AMOUNT)
end
function SendMailFrame_Update()
    if attached then SendMailCODButton:Enable() else SendMailRadioButton_OnClick(1); SendMailCODButton:Disable() end
    local colour = GetSendMailPrice() > GetMoney() and RED_FONT_COLOR or HIGHLIGHT_FONT_COLOR
    SetMoneyFrameColor("SendMailCostMoneyFrame", colour.r, colour.g, colour.b)
    SendMailFrame_CanSend()
end
function SendMailFrame_CanSend()
    if SendMailNameEditBox:GetText() ~= "" and SendMailSubjectEditBox:GetText() ~= "" then
        SendMailMailButton:Enable() else SendMailMailButton:Disable() end
end
function SendMailFrame_Reset()
    SendMailNameEditBox:SetText(""); SendMailSubjectEditBox:SetText(""); SendMailBodyEditBox:SetText("")
    SendMailFrame_Update(); MoneyInputFrame_ResetMoney(SendMailMoney); SendMailRadioButton_OnClick(1)
end
GameTooltip = frame("GameTooltip", "GameTooltip")
-- The client's own handler (FrameXML MailFrame.lua:27), registered before any
-- addon's. Closing the mailbox ends it, then closes the open mail (MailFrame.xml:1111).
function MailFrame_OnEvent()
    if event == "MAIL_SHOW" then mailboxOpen = true; MailFrame:Show(); MailFrameTab_OnClick(1); CheckInbox()
    elseif event == "MAIL_INBOX_UPDATE" then InboxFrame_Update()
    elseif event == "MAIL_SEND_SUCCESS" then SendMailFrame_Reset()
    elseif event == "MAIL_FAILED" then SendMailMailButton:Enable()
    elseif event == "MAIL_CLOSED" then mailboxOpen = nil; MailFrame:Hide(); OpenMailFrame:Hide()
    elseif event == "CLOSE_INBOX_ITEM" and InboxFrame.openMailID == arg1 then OpenMailFrame:Hide() end
end
MailFrame:SetScript("OnEvent", function() MailFrame_OnEvent() end)
-- FrameXML Minimap.xml:282: "You have unread mail" follows HasNewMail at each UPDATE_PENDING_MAIL.
MiniMapMailFrame = frame("Frame", "MiniMapMailFrame"); MiniMapMailFrame:Hide()
MiniMapMailFrame:SetScript("OnEvent", function() if HasNewMail() then MiniMapMailFrame:Show() else MiniMapMailFrame:Hide() end end)
MiniMapMailFrame:RegisterEvent("UPDATE_PENDING_MAIL")
for _, e in ipairs({ "MAIL_SHOW", "MAIL_INBOX_UPDATE", "MAIL_SEND_SUCCESS", "MAIL_FAILED", "MAIL_CLOSED",
    "CLOSE_INBOX_ITEM" }) do MailFrame:RegisterEvent(e) end

-- The server's mail: { sender, subject, money, cod, item = { name, count }, gm, returned,
-- npc, codPayment, bare, copied, expired, max }; the client's list, `inbox`, is made from it.
server, inbox, requests, log, dropped = {}, {}, {}, {}, {}
LISTED = 50
-- Every request, list and letter sent (`wire`: what, and the frame's clock `now`),
-- each one sent inside an answer's events (`inside`), inside one in which the client
-- sent a request of its own (`together`: its delete of an emptied mail, or an
-- expired mail's as a list comes), or while another was still out (`overlap`, the
-- client's own deletes included; Inbox.lua's header: One at a time).
wire, inside, together, overlap, answering, clientSent = {}, {}, {}, {}, false, false
local function sending(what)
    wire[#wire + 1] = { what, now }
    if answering then inside[#inside + 1] = what end
    if answering and clientSent then together[#together + 1] = what end
    if #requests > 0 or letterOut then overlap[#overlap + 1] = what end
end
-- The server's lists are not addon Lua: no Lua 5.0 stored size.
function drop(list, i) local v = list[i]; for j = i, #list do list[j] = list[j + 1] end; return v end
local function indexOf(list, m) for i, v in ipairs(list) do if v == m then return i end end end
local function auction(m) return string.find(m.sender or "", "Auction House$") ~= nil end
local function carries(m) return (m.money or 0) > 0 or m.item ~= nil end
local function canDelete(m) return m.returned or m.codPayment or m.npc or auction(m) or not carries(m) end
local function canReturn(m) return not canDelete(m) end
function GetInboxNumItems() return #inbox end
function GetInboxHeaderInfo(i)
    local m = inbox[i]
    if not m then return end
    return nil, "stationery", m.sender, m.subject or "", m.money or 0, m.cod or 0, 3, m.item and 1, m.read,
        m.returned, m.copied, 1, m.gm
end
function GetInboxItem(i)
    local m = inbox[i]
    if m and m.item then return m.item[1], "icon", m.item[2] or 1 end
end
-- Unread mail (WoW.exe 1.12.1): the server's count, as MaNGOS keeps it (down only
-- when a mail is read); the client's answer from it (HasNewMail: the next mail
-- time is 0); whether the client asks again as the mailbox closes (reask).
unread, nextMail, reask, reads, texts, trace, unreadGone = 0, -1, false, 0, {}, {}, {}
function HasNewMail() if nextMail == 0 then return 1 end end
function askUnread() nextMail = unread > 0 and 0 or -86400; fire("UPDATE_PENDING_MAIL") end
-- Reading marks the mail read at once; its text, when the client must ask for it, comes later.
function GetInboxText(i)
    local m = inbox[i]
    if not m then return end
    if not m.read then
        reads, m.read, reask = reads + 1, 1, true
        if unread > 0 then unread = unread - 1 end
        trace[#trace + 1] = "read " .. i
        fire("MAIL_INBOX_UPDATE")
    end
    if not m.cached and not m.bare and not m.asking then m.asking = true; texts[#texts + 1] = m end
    if m.cached and not auction(m) then return "text" end
end
function InboxItemCanDelete(i) local m = inbox[i]; return m and canDelete(m) and 1 or nil end
clientBusy, droppedLetters = false, 0
-- A request carries the texts asked for before it: the server answers in turn.
local function textsAsked() local t = texts; texts = {}; return t end
local function ask(kind, i, ok)
    local m = inbox[i]
    if clientBusy or not mailboxOpen or not m or ok and not ok(m) then
        dropped[#dropped + 1] = kind .. " " .. tostring(i)
        return
    end
    sending(kind .. " " .. i)
    clientBusy = true
    log[#log + 1] = kind .. " " .. i
    trace[#trace + 1] = kind .. " " .. i
    requests[#requests + 1] = { kind, m, texts = textsAsked() }
end
function TakeInboxMoney(i) ask("money", i) end
function TakeInboxItem(i) ask("item", i) end
function TakeInboxTextItem(i) ask("text", i) end
function DeleteInboxItem(i) ask("delete", i, canDelete) end
function ReturnInboxItem(i) ask("return", i, canReturn) end
checks, fetches = 0, 0
function CheckInbox()
    checks = checks + 1
    if clientBusy or not mailboxOpen then return end
    if fetchedAt and GetTime() < fetchedAt + 60 then return fire("MAIL_INBOX_UPDATE") end
    sending("list")
    fetches, fetchedAt, clientBusy = fetches + 1, GetTime(), true
    requests[#requests + 1] = { "list", texts = textsAsked() }
end
-- After a take the client deletes some mail itself: an auction mail or a C.O.D.
-- payment emptied of its money, an auction mail or a bare one of its item.
local function autoDeletes(kind, m)
    if kind == "money" then return m.codPayment or auction(m) and not m.item end
    return (auction(m) or m.bare) and (m.money or 0) == 0
end
local function remove(m)
    local s = indexOf(server, m)
    if s then drop(server, s) end
    local i = indexOf(inbox, m)
    if i then drop(inbox, i) end
    return i
end
bagsFull, taken, sentBack = false, {}, {}
-- Answers come a frame or more apart: after each, the client draws a frame (step(0)).
local function respond(r)
    for _, m in ipairs(r.texts or {}) do m.cached, m.asking = true, nil; fire("MAIL_INBOX_UPDATE") end
    local kind, m = r[1], r[2]
    if kind == "list" then
        for i = #inbox, 1, -1 do inbox[i] = nil end
        for _, mail in ipairs(server) do
            if mail.expired then requests[#requests + 1] = { "expire", mail }; clientSent = true
            elseif #inbox < LISTED then inbox[#inbox + 1] = mail end
        end
        clientBusy = false
        return fire("MAIL_INBOX_UPDATE")
    end
    local i, err = indexOf(inbox, m), nil
    if not indexOf(server, m) then err = ERR_MAIL_DATABASE_ERROR
    elseif kind == "money" then money = money + (m.money or 0); m.money = 0
    elseif kind == "item" then
        if not m.item then err = ERR_MAIL_DATABASE_ERROR
        elseif bagsFull then err = ERR_INV_FULL
        elseif m.max then err = ERR_ITEM_MAX_COUNT
        else taken[#taken + 1] = m.item[1]; m.item = nil end
    elseif kind == "text" then m.copied = 1
    else -- deleted or sent back: by Mail, the client's buttons, the client itself, or expired
        if kind == "return" then sentBack[#sentBack + 1] = m.sender end
        if kind ~= "expire" and not m.read then unreadGone[#unreadGone + 1] = m.sender or "?" end
        if remove(m) then fire("MAIL_INBOX_UPDATE") end
        kind = nil
    end
    if kind and not err then
        if i and (kind == "money" or kind == "item") and autoDeletes(kind, m) then
            requests[#requests + 1] = { "auto", m }
            clientSent = true
            log[#log + 1] = "auto " .. i
            trace[#trace + 1] = "auto " .. i
            fire("CLOSE_INBOX_ITEM", i)
        end
        fire("MAIL_INBOX_UPDATE")
    end
    if err then fire("UI_ERROR_MESSAGE", err) end
    clientBusy = false
    fire("MAIL_FAILED")
end
function answer(between)
    local r = drop(requests, 1)
    if not r then return end
    answering, clientSent = true, false
    respond(r)
    answering = false
    if between then between() end
    step(0)
end
function answerAll() for _ = 1, 500 do if #requests == 0 then return end; answer() end end
function mail(m) server[#server + 1] = m; if not m.read then unread = unread + 1 end; return m end
-- New mail goes on top, as the server keeps it.
local function onTop(m)
    for j = #server, 1, -1 do server[j + 1] = server[j] end
    server[1] = m
    unread = unread + 1
end
-- New mail (SMSG_RECEIVED_MAIL): with the mailbox open the client only asks about
-- it as the mailbox closes; with it closed the notice shows at once.
function arrive(m)
    onTop(m)
    if mailboxOpen then reask = true else nextMail = 0; fire("UPDATE_PENDING_MAIL") end
    return m
end
-- The client closes the mailbox: MAIL_CLOSED, then, if a mail was read or came
-- while it was open, it asks the server whether any mail is unread.
function closeMailbox()
    fire("MAIL_CLOSED")
    if reask then reask, nextMail = false, -1; askUnread() end
end

-- Bags: bags[bag][slot] = { id, guid, name, count, soulbound }.
bags, locks, nextGUID = { [0] = {}, {}, {}, {}, {} }, {}, 1
function give(bag, slot, name, count, soulbound)
    local guid = string.format("0x%016X", nextGUID); nextGUID = nextGUID + 1
    bags[bag][slot] = { id = 1000 + nextGUID, guid = guid, name = name, count = count or 1, soulbound = soulbound }
    return guid
end
function itemAt(guid) for b, slots in pairs(bags) do for s, it in pairs(slots) do if it.guid == guid then return it, b, s end end end end
-- A location table or the item's GUID string (ClassicAPI Item.md, "`itemLocation` argument shapes").
local function at(loc)
    if type(loc) == "string" then return (itemAt(loc)) end
    return loc and bags[loc.bagID] and bags[loc.bagID][loc.slotIndex]
end
function move(fromBag, fromSlot, toBag, toSlot) bags[toBag][toSlot], bags[fromBag][fromSlot] = bags[fromBag][fromSlot], nil end
function sell(bag, slot) bags[bag][slot] = nil end
C_Item = {
    GetItemGUID = function(loc) local it = at(loc); return it and it.guid end,
    GetItemLocation = function(guid) local _, b, s = itemAt(guid); if b then return { bagID = b, slotIndex = s } end end,
    IsItemGUIDInInventory = function(guid) return itemAt(guid) ~= nil end,
    GetItemID = function(loc) local it = at(loc); return it and it.id end,
    GetItemIcon = function(loc) local it = at(loc); return it and "icon:" .. it.name end,
    GetStackCount = function(loc) local it = at(loc); return it and it.count or 0 end,
    LockItem = function(loc) local it = at(loc); if it then locks[it.guid] = true; fire("ITEM_LOCK_CHANGED") end end,
    IsBound = function(loc) local it = at(loc); return it and it.soulbound and true or false end,
    GetItemData = function(loc) local it = at(loc); if it then return { isConjured = it.conjured, bindType = it.quest and 4 or 0 } end end,
    GetItemLink = function(loc) local it = at(loc); return it and "[" .. it.name .. "]" end,
    UnlockItem = function(loc) local it = at(loc); if it then locks[it.guid] = nil; fire("ITEM_LOCK_CHANGED") end end,
    IsLocked = function(loc) local it = at(loc); return it and locks[it.guid] or false end,
}
function locked(guid) return locks[guid] == true end
function GetContainerItemInfo(b, s) local it = bags[b][s]; if it then return "icon", it.count, locks[it.guid] end end
function PickupContainerItem(b, s)
    local it = bags[b][s]
    if cursor or not it or locks[it.guid] then return end
    cursor = it.guid; locks[it.guid] = true
end
function ClearCursor() if cursor then locks[cursor] = nil; cursor = nil end end
function CursorHasItem() return cursor and 1 or nil end
function GetCursorInfo() local it = cursor and itemAt(cursor); if it then return "item", it.id, "link" end end
-- An ItemLocation for an item picked up from a bag (ClassicAPI Cursor.md, "C_Cursor.GetCursorItem()").
C_Cursor = { GetCursorItem = function()
    if not cursor then return end
    local _, b, s = itemAt(cursor)
    if b then return { bagID = b, slotIndex = s, IsBagAndSlot = function() return true end } end
end }
used = {}
function UseContainerItem(b, s) used[#used + 1] = b .. ":" .. s end
function ContainerFrameItemButton_OnClick(button)
    local b, s = this:GetParent():GetID(), this:GetID()
    if button ~= "RightButton" then return PickupContainerItem(b, s) end
    if MailFrame:IsShown() and SendMailFrame:IsShown() and not IsShiftKeyDown() then
        PickupContainerItem(b, s); ClickSendMailItemButton(); ClearCursor()
    else
        UseContainerItem(b, s)
    end
end
local bagFrames, bagButtons = {}, {}
function rightClickBag(b, s)
    bagFrames[b] = bagFrames[b] or CreateFrame("Frame"); bagFrames[b]:SetID(b)
    local key = b .. ":" .. s
    bagButtons[key] = bagButtons[key] or CreateFrame("Button", nil, bagFrames[b]); bagButtons[key]:SetID(s)
    local was = this; this = bagButtons[key]
    ContainerFrameItemButton_OnClick("RightButton")
    this = was
end
clicks = 0
function ClickSendMailItemButton()
    clicks = clicks + 1
    if cursor then
        local it = itemAt(cursor)
        if it.soulbound then return end -- the client refuses; it stays on the cursor
        attached, cursor = cursor, nil
    elseif attached then cursor, attached = attached, nil end
    fire("MAIL_SEND_INFO_UPDATE")
end
function GetSendMailItem() local it = attached and itemAt(attached); if it then return it.name, "icon", it.count end end
function GetSendMailItemLink() local it = attached and itemAt(attached); if it then return "link", it.id end end
sent = {}
function SetSendMailMoney(c) sendMoney = c end
function SetSendMailCOD(c) sendCOD = c end
-- A letter is a request too: one at a time.
function SendMail(to, subject, body)
    if clientBusy or not mailboxOpen then droppedLetters = droppedLetters + 1; return end
    sending("letter")
    clientBusy, letterOut = true, true
    sent[#sent + 1] = { to = to, subject = subject, body = body, item = GetSendMailItem(), money = sendMoney, cod = sendCOD }
    sendMoney, sendCOD = nil, nil
end
-- The letter's answer: MAIL_SEND_SUCCESS, then the client is free (MAIL_FAILED).
function deliver(between)
    if not letterOut then return end
    letterOut = nil
    if attached then local _, b, s = itemAt(attached); bags[b][s] = nil; locks[attached] = nil; attached = nil end
    answering = true
    fire("MAIL_SEND_SUCCESS")
    clientBusy = false
    fire("MAIL_FAILED")
    answering = false
    if between then between() end
    step(0)
end
-- The letter fails: its error (none for some), then MAIL_FAILED.
function refuse(err)
    letterOut = nil
    answering = true
    if err then fire("UI_ERROR_MESSAGE", err) end
    clientBusy = false
    fire("MAIL_FAILED")
    answering = false
    step(0)
end
function deliverAll() for _ = 1, 30 do if not letterOut then return end; deliver() end end

-- ClassicAPI's name completion ("## AutoComplete"): the text before the cursor
-- starts the name, the text after it comes later in the name (cursor < 0: the end).
Enum = { AutoCompleteEntryFlag = { InGroup = 1, InGuild = 2, Friend = 4, InteractedWith = 16, Online = 32,
    AccountCharacter = 128 } }
known = {}
C_AutoComplete = { GetAutoCompleteResults = function(text, n, cursor)
    if cursor < 0 or cursor > #text then cursor = #text end
    local before, after = string.upper(string.sub(text, 1, cursor)), string.upper(string.sub(text, cursor + 1))
    local r = {}
    for _, name in ipairs(known) do
        local upper = string.upper(name)
        if string.find(upper, before, 1, true) == 1 and string.find(upper, after, #before + 1, true) and #r < n then
            r[#r + 1] = { name = name }
        end
    end
    return r
end }

function chatText() return table.concat(chat, "\n") end
function click(w, button) run(w, "OnClick", button or "LeftButton") end
function rightClickRow(i) InboxFrame_Update(); run(_G["MailItem" .. i .. "Button"], "OnClick", "RightButton") end
function leftClickRow(i) InboxFrame_Update(); run(_G["MailItem" .. i .. "Button"], "OnClick", "LeftButton") end
function busy()
    local out = {}
    for _, w in ipairs(widgets) do
        if w ~= MailFrame and w ~= MiniMapMailFrame then for e in pairs(w.events) do out[#out + 1] = e end end
        if w.scripts.OnUpdate then out[#out + 1] = "OnUpdate" end
    end
    table.sort(out)
    return table.concat(out, ",")
end
'''


def load(saved="", setup="", login=True, show=True):
    """Mail loaded over `saved` (Lua that sets MailDB); with `login` the
    player has logged in; with `show` a mailbox is open."""
    lua = wowkit.runtime()
    lua.execute(MOCK)
    lua.execute(setup)
    wowkit.load_addon(lua, ROOT, "Mail", saved=saved or None)
    if login:
        lua.execute('fire("PLAYER_LOGIN"); askUnread()')
    if show:
        lua.execute('fire("MAIL_SHOW"); answerAll()')
    return lua


def slots(lua):
    """The send slots' icons, in order, "" for an empty one."""
    return lua.eval('''(function()
        local out = {}
        for _, w in ipairs(widgets) do
            if w.kind == "Button" and w.parent == SendMailFrame and w.id and w.id > 0 then
                out[w.id] = w.icon and w.icon.shown and w.icon.texture or ""
            end
        end
        return table.concat(out, ",")
    end)()''')
