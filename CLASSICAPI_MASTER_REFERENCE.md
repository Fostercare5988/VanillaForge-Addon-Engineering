# ClassicAPI: where to look, and what the docs do not say

ClassicAPI's own docs are the reference: `.private/upstream/classicapi/`
(`python -B tools/fetch_upstream_docs.py`), at the release the client runs. This file
holds only what they lack; a copy of them here went stale (until 2026-12-04 it was
3,996 lines, and said sliders have no `Enable`).

| Question | Where |
| --- | --- |
| A function, method or event | `docs/api/`, one page per system (`docs/api/README.md` lists every function): search for the name, or for the job in its pages (Action, Aura, Container, Cooldown under Frame, CombatLog, Input, Item, Lua, Macros, NamePlate, Spell, Unit, UnitAuras...) |
| An event's arguments | `docs/Events.md`, then `docs/api/Events.md` |
| What the 1.12 client itself has | `docs/BlizzardScriptAPI.md`, `docs/raw_globals.txt`, `docs/raw_methods.txt` |
| How a helper library or the Settings window works | its Lua: `src/embed/AddOns/!!!ClassicAPI/` |
| What a page leaves open: when an event fires, what counts as what | its C++ source at the pinned release, `src/` ([brues-code/ClassicAPI](https://github.com/brues-code/ClassicAPI), read only) |
| What upstream still wants to build | `TODO.md` (a wish, not an API) |
| In game | `/classicapi`, `/dump`, `/etrace`, `/fstack`, `/tinspect` |

A name from Retail or Classic Era proves nothing until it is found there.

## What catches people out

Each is in `docs/api/` under the name given; the rest are ours.

- **Auras:** a `C_UnitAuras` index is not a `UnitBuff` index, and it moves when an aura
  goes: keep `auraInstanceID`. `expirationTime` 0 means unknown, not gone.
  `C_UnitAuras.UnitAura` returns no rank, and makes no table.
- **`UNIT_AURA_DELTA`** reuses its tables, and says nothing when a token (`target`,
  `nameplate3`) gets another unit: read all auras then.
- **The `CROWD_CONTROL` aura filter** counts slows. For what takes control ask the spell's
  effects for one of its ten aura codes: 2, 5, 6, 7, 12, 25, 26, 27, 60, 67
  (`src/spell/CrowdControl.cpp`; KNOWN_PATTERNS KP-68).
- **`GROUP_ROSTER_UPDATE`** follows every `PARTY_MEMBERS_CHANGED` and `RAID_ROSTER_UPDATE`,
  once a frame: ranks, subgroups and who is online too, not only members
  (`src/group/RosterUpdate.cpp`).
- **`C_Timer.NewTimer` and `NewTicker`** pass their handle to the callback, `After`
  passes nothing.
- **`string.gsub`** with a function: `nil` removes the match (5.1 keeps it).
- **`IsSpellInRange`, `IsItemInRange`:** `nil` is "no answer", not "out of range".
- **Combat log filters, `SetModernScriptArgs`, soft targeting and the `nameplate*` cvars**
  (alpha, distance, stacking) belong to the player or to every addon: read them, do not
  set them.
- **`UnitGUID`** is a `0x...` string. `UnitPosition`: see
  [ENGINE_REFERENCE.md](ENGINE_REFERENCE.md#superwow-superwowwikifeaturesmd).
- **A unit button's `OnClick`** (a frame with a `type*` attribute) runs with no arguments
  for a click that has no verb: take the frame from a closure and the button from
  `GetMouseButtonClicked()` (AutoBG, in play, 2026-11-23).

### Modifier event state ordering

`MODIFIER_STATE_CHANGED` fires before the client's own `IsShiftKeyDown()` and
`IsControlKeyDown()` change. In its handler, read left and right
(`IsLeftShiftKeyDown() or IsRightShiftKeyDown()`).

### Table lengths

`#` reads the table; `table.getn`, `insert` and `remove` keep a stored length. Use one
of the two per list (KNOWN_PATTERNS KP-65), and leave `table.getn` in code that counts
on the stored one: `n` fields, trailing nils, tables with weak values (`docs/api/Lua.md` "Stale
table lengths").

### Cooldown API

A `Cooldown` frame (`CreateFrame("Cooldown", ...)`) draws its own sweep, countdown
number and end (`OnCooldownDone`). The same template on a `Model` frame is the 1.12
sweep, with a Model's cost each frame: change the frame type. An addon that writes its
own countdown calls `SetHideCountdownNumbers(true)`, or both show.

### Nameplate alpha

Inside a nameplate the client's rule holds, not `GetEffectiveAlpha`'s (docs/api/Frame.md):
a frame that never called `SetAlpha` fades with the plate, also one made while the plate is
faded; one that did keeps its own. So do not call it on a part that must fade. How far a
plate fades is the player's: a target (`nameplateNotSelectedAlpha`) and, if turned on, a
unit out of sight (`nameplateOccludedAlphaMult`).

### Sorting bags

`C_Container.SortBags()` sorts over several server updates and ignores a second call
meanwhile. `BAG_UPDATE_DELAYED` redraws the view; it does not say the sort is done.

## Settings window

One window holds every option page: ClassicAPI's port of the modern client's
Settings window (`SettingsPanel`). It opens from **AddOn Options** in the game
menu; ClassicAPI's own pages are on the first tab, addon pages on the AddOns
tab. `docs/api/` has only the InterfaceOptions and SettingsUtil pages; this is read from
the window's own Lua (`src/embed/AddOns/!!!ClassicAPI/Settings/`; `Options/Panel.lua`
is a working example). Every maintained addon has its options there.

**A page the window draws** (a vertical layout: label, control, tooltip,
search and Defaults come free):

```lua
local category
SettingsRegistrar:AddRegistrant(function()
    local layout
    category, layout = Settings.RegisterVerticalLayoutCategory("MyAddon")
    local sound = Settings.RegisterAddOnSetting(category, "MyAddon_Sound", "sound", MyAddonDB,
        Settings.VarType.Boolean, "Play a sound", true)
    Settings.CreateCheckbox(category, sound, "Tooltip text.")
    Settings.RegisterAddOnCategory(category)
end)
SlashCmdList.MYADDON = function() Settings.OpenToCategory(category:GetID()) end
```

- `SettingsRegistrar:AddRegistrant(fn)` runs `fn` once `VARIABLES_LOADED` and
  `PLAYER_ENTERING_WORLD` have both fired (at once when they already have), so
  the saved table exists. After all registrants, `SETTINGS_LOADED` fires once.
- Categories: `Settings.RegisterVerticalLayoutCategory(name)` and
  `Settings.RegisterVerticalLayoutSubcategory(parent, name)` return `category,
  layout`. `Settings.RegisterAddOnCategory(category)` lists a top category on
  the AddOns tab. `category:GetID()` is what `Settings.OpenToCategory(id)` and
  `Settings.GetCategory(id)` take. `category:SetExpanded(true)` opens it in the
  window's list with its subcategories shown (`Blizzard_Category.lua:116`);
  `Settings.OpenToCategory` opens only the target's parents.
- Settings (each returns a setting object):
  `Settings.RegisterAddOnSetting(category, variable, key, tbl, varType, name, default)`
  keeps the value in `tbl[key]` and writes the default there when it is `nil`;
  `Settings.RegisterProxySetting(category, variable, varType, name, default, getValue, setValue)`
  keeps it wherever the two functions do;
  `Settings.RegisterCVarSetting(category, cvar, varType, name)` is a cvar.
  `variable` must be unique across all addons: prefix it with the addon's
  name. `varType` is `Settings.VarType.Boolean`, `.Number` or `.String`; a
  write of another type raises an error.
- A setting: `GetValue()`, `SetValue(value)`, `GetDefaultValue()`,
  `SetValueToDefault()`, and `NotifyUpdate()` after the value was changed from
  outside the window, so the control redraws. By name:
  `Settings.GetValue(variable)`, `Settings.SetValue(variable, value)`,
  `Settings.NotifyUpdate(variable)`.
- Hearing a change: `setting:SetValueChangedCallback(function(setting, value) end)`
  or `Settings.SetOnValueChangedCallback(variable, function(owner, setting, value) end, owner)`.
  It fires on every write, Defaults included. Addon, proxy and cvar settings
  write at once; there is no Apply step unless a setting carries
  `Settings.CommitFlag.Apply`.
- Controls, each returning an initializer (the row):
  `Settings.CreateCheckbox(category, setting, tooltip)`;
  `Settings.CreateSlider(category, setting, options, tooltip)` with
  `options = Settings.CreateSliderOptions(min, max, step)` and
  `options:SetLabelFormatter(MinimalSliderWithSteppersMixin.Label.Right [, format])`
  to show the value;
  `Settings.CreateDropdown(category, setting, optionsFunc, tooltip)`, where
  `optionsFunc` returns `container:GetData()` of a
  `Settings.CreateControlTextContainer()` filled with
  `container:Add(value, label [, tooltip])`. Filled with
  `container:AddCheckbox(value, label [, tooltip])` instead, the options are
  ticks over a number setting, option `value` being its bit `value - 1`
  (`Blizzard_Settings.lua:545`): several in one dropdown, as a proxy setting
  can keep them, one switch each. `row.getSelectionTextFunc = function(selections) return text end`
  sets the text shown on a dropdown or a checkbox-dropdown row's dropdown
  (`Blizzard_SettingControls.lua:683`, `:1228`); `nil` shows the ticked labels;
  `Settings.CreateColorSwatch(category, setting, tooltip)` on a string setting
  that holds a hex color (`CreateColorFromHexString`).
- Rows added with `layout:AddInitializer(row)`:
  `CreateSettingsListSectionHeaderInitializer(text [, tooltip])`;
  `CreateSettingsButtonInitializer(name, buttonText, onClick, tooltip, addSearchTags)`
  (`addSearchTags` must be `true` or `false`);
  `CreateSettingsCheckboxSliderInitializer(cbSetting, cbLabel, cbTooltip, sliderSetting, sliderOptions, sliderLabel, sliderTooltip)`;
  `CreateSettingsCheckboxDropdownInitializer(cbSetting, cbLabel, cbTooltip, dropdownSetting, dropdownOptions, dropDownLabel, dropDownTooltip)`;
  `CreateSettingsCheckboxWithButtonInitializer(setting, buttonText, buttonClick, evaluateState, clickRequiresSet, tooltip)`;
  a key binding row,
  `CreateKeybindingEntryInitializer(C_KeyBindings.GetBindingIndex(action), true)`;
  and ClassicAPI's own number box for a setting that takes any number,
  `Settings.CreateControlInitializer("ClassicAPISettingsNumberBoxControlTemplate", setting, nil, tooltip)`
  (it writes on Enter or when it loses the focus).
- A row can depend on another:
  `row:SetParentInitializer(parentRow, function() return parentSetting:GetValue() end)`
  indents it and greys it out while the function returns false;
  `row:AddModifyPredicate(fn)` greys it out with no parent, for a switch on
  another page (`Blizzard_SettingControls.lua:164`).
  `row:AddShownPredicate(fn)` hides it; `row:AddSearchTags(...)` adds words
  the search finds.
- A page shows about 552 pixels before it scrolls: a section heading is 45
  high and a control row 26, with 9 between rows and 10 above and below
  (`Blizzard_SettingsList.lua:54`, `Blizzard_SettingControls.xml:18`).
- **Defaults** needs no addon code: the button asks All Settings or These
  Settings, writes each setting's default and fires its callback.
- **Opening the window is slow, whichever page.** Seen in `/lag`, 2026-12-08:
  from the Game Menu 129 and 137 ms frames (113 and 122 ms between the Game Menu
  closing and the window's `OnShow`, in no script the profiler then timed; its
  `OnShow`, which shows the first page, 4 ms); by `Settings.OpenToCategory` 109 and
  137 ms inside the window's `SETTINGS_PANEL_OPEN`. So an addon's page adds a few ms
  at most, and the time is the window's own: `ShowUIPanel` (a "center" panel:
  `CloseWindows`, `CloseAllBags`, `UIParent.lua:914`) and the show. UNVERIFIED where
  inside: the ScrollBoxes lay out again on `OnSizeChanged`
  (`FrameXML/Scroll/ScrollBox.lua:127`), and `OpenToCategory` marks the page expanded,
  so `SetCurrentCategory` builds the category list twice
  (`Settings/Blizzard_CategoryList.lua`, `SetCurrentCategory`). `/lag` from
  !ErrorLog 1.1.0 times OnClick and OnSizeChanged and names the page, so the next
  report places it.
- From upstream's port notes: the slider rounds to its step in single
  precision, and a value set from a setting does not report back as a change;
  the window cannot be moved or resized; it has no Keybindings category yet.

**A page the addon draws** (a canvas): `Settings.RegisterCanvasLayoutCategory(frame, name)`,
then `Settings.RegisterAddOnCategory(category)`. The window calls the frame's
`OnCommit`, `OnDefault` and `OnRefresh` when it has them. The older
`InterfaceOptions_AddCategory(panel)` makes the same kind of page:
`panel.name` is also the category ID, `panel.parent` names a category from
either API, `okay` runs on Close, Apply and Escape, `cancel` only when the
window closes without a commit, `default` from the Defaults dialog, `refresh`
when the window opens and each time the panel shows.
`InterfaceOptionsFrame_OpenToCategory(panelOrName)` still works, and the
`InterfaceOptionsFrame*` names are parts of the new window
(`InterfaceOptionsFrame` is `SettingsPanel`).

`C_SettingsUtil.OpenSettingsPanel([categoryID [, scrollToElementName]])` fires
`SETTINGS_PANEL_OPEN` with both arguments, and the window opens on that event;
`Settings.OpenToCategory` calls it.
