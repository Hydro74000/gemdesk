import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    title: backend.i18n["settings.title"]
    width: 540
    height: Math.min(540, Math.max(420, (parent ? parent.height - 48 : 500)))
    modal: true
    anchors.centerIn: Overlay.overlay

    property bool _sandbox: false
    property bool _notifications: true
    property bool _notifyPerm: true
    property bool _notifyFinish: true
    property bool _startMin: false
    property bool _closeTray: true
    property bool _showThinking: false
    property bool _compactSteps: true
    property string _krunnerPrefix: "gem"
    property string _language: "auto"
    property string _themeMode: "auto"
    property int _uiZoom: 100
    property int _fontSize: 13
    property int _usageInterval: 120
    property bool _checkUpdates: true
    property string _updateChannel: "auto"
    property string _dictBackend: "gemini"
    property bool _dictCleanup: true
    property bool _dictAutoPaste: true
    property string _dictLanguage: "auto"
    property string _whisperCommand: ""
    property string _whisperModel: "base"

    onOpened: {
        var s = backend.settingsMap
        _sandbox = Boolean(s.sandbox)
        _notifications = Boolean(s.notifications)
        _notifyPerm = Boolean(s.notify_on_permission)
        _notifyFinish = Boolean(s.notify_on_finish)
        _startMin = Boolean(s.start_minimized)
        _closeTray = Boolean(s.close_to_tray)
        _showThinking = Boolean(s.show_thinking_expanded)
        _compactSteps = s.compact_tool_steps !== false
        _krunnerPrefix = s.krunner_prefix || "gem"
        _language = s.language || "auto"
        _themeMode = s.theme_mode || "auto"
        _uiZoom = s.ui_zoom || 100
        _fontSize = s.font_size || 13
        _usageInterval = s.usage_refresh_seconds || 120
        _checkUpdates = s.check_updates_enabled !== false
        _updateChannel = s.update_channel || "auto"
        _dictBackend = s.dictation_backend || "gemini"
        _dictCleanup = s.dictation_cleanup !== false
        _dictAutoPaste = s.dictation_auto_paste !== false
        _dictLanguage = s.dictation_language || "auto"
        _whisperCommand = s.whisper_command || ""
        _whisperModel = s.whisper_model || "base"
        backend.refreshDictationStatus()

        var dbList = ["gemini", "whisper"]
        var di = dbList.indexOf(_dictBackend)
        dictBackendBox.currentIndex = di >= 0 ? di : 0

        var wmList = ["tiny", "base", "small", "medium", "large-v3-turbo"]
        var wi = wmList.indexOf(_whisperModel)
        whisperModelBox.currentIndex = wi >= 0 ? wi : 1

        var dlCodes = ["auto", "fr", "en", "de", "nl", "es", "pt", "ja", "zh-TW"]
        var dli = dlCodes.indexOf(_dictLanguage)
        dictLangBox.currentIndex = dli >= 0 ? dli : 0

        var chList = ["auto", "stable", "unstable"]
        var ci = chList.indexOf(_updateChannel)
        updateChannelBox.currentIndex = ci >= 0 ? ci : 0

        var tmList = ["auto", "light", "dark"]
        var ti = tmList.indexOf(_themeMode)
        themeModeBox.currentIndex = ti >= 0 ? ti : 0

        var lOpts = backend.languageOptions || []
        var li = 0
        for (var i = 0; i < lOpts.length; i++) {
            if (lOpts[i].code === _language) {
                li = i
                break
            }
        }
        languageBox.currentIndex = li

        zoomSlider.value = _uiZoom
        zoomSpin.value = _uiZoom
        fontSpin.value = _fontSize
        usageSpin.value = _usageInterval
    }

    onAccepted: {
        var chList = ["auto", "stable", "unstable"]
        var tmList = ["auto", "light", "dark"]
        var dbList = ["gemini", "whisper"]
        var wmList = ["tiny", "base", "small", "medium", "large-v3-turbo"]
        var dlCodes = ["auto", "fr", "en", "de", "nl", "es", "pt", "ja", "zh-TW"]
        var lOpts = backend.languageOptions || []
        var selLang = (lOpts[languageBox.currentIndex] && lOpts[languageBox.currentIndex].code) || "auto"
        backend.updateSettings({
            sandbox: sandboxSwitch.checked,
            notifications: notifSwitch.checked,
            notify_on_permission: permNotifSwitch.checked,
            notify_on_finish: finishNotifSwitch.checked,
            start_minimized: startMinSwitch.checked,
            close_to_tray: closeTraySwitch.checked,
            show_thinking_expanded: thinkSwitch.checked,
            compact_tool_steps: compactStepsSwitch.checked,
            krunner_prefix: prefixField.text.trim() || "gem",
            language: selLang,
            theme_mode: tmList[themeModeBox.currentIndex] || "auto",
            ui_zoom: zoomSpin.value,
            font_size: fontSpin.value,
            usage_refresh_seconds: usageSpin.value,
            check_updates_enabled: autoCheckUpdSwitch.checked,
            update_channel: chList[updateChannelBox.currentIndex] || "auto",
            dictation_backend: dbList[dictBackendBox.currentIndex] || "gemini",
            dictation_cleanup: dictCleanupSwitch.checked,
            dictation_auto_paste: dictAutoPasteSwitch.checked,
            dictation_language: dlCodes[dictLangBox.currentIndex] || "auto",
            whisper_command: whisperCmdField.text.trim(),
            whisper_model: wmList[whisperModelBox.currentIndex] || "base"
        })
    }

    onRejected: {
        // Revert live-previewed appearance controls if user cancels
        if (backend.language !== root._language) backend.setLanguage(root._language)
        if (backend.themeMode !== root._themeMode) backend.setThemeMode(root._themeMode)
        if (backend.uiZoom !== root._uiZoom) backend.setUiZoom(root._uiZoom)
    }

    footer: Rectangle {
        implicitHeight: 50
        color: "transparent"
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            color: backend.theme.border
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 8
            Item { Layout.fillWidth: true }
            Button {
                text: backend.i18n["common.cancel"]
                onClicked: root.reject()
            }
            Button {
                text: backend.i18n["common.save"]
                onClicked: root.accept()
                background: Rectangle {
                    radius: 6
                    color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                }
                contentItem: Text {
                    text: parent.text
                    color: "#ffffff"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }

    background: Rectangle {
        radius: 12
        color: backend.theme.card
        border.color: backend.theme.border
        border.width: 1
    }

    header: ColumnLayout {
        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 18
            Layout.rightMargin: 18
            Layout.topMargin: 14
            Layout.bottomMargin: 8

            Text {
                Layout.fillWidth: true
                text: backend.i18n["settings.title"]
                color: backend.theme.text
                font.pixelSize: 15
                font.weight: Font.Bold
            }
            Text {
                text: "v" + backend.appVersion
                color: backend.theme.textMuted
                font.pixelSize: 11
            }
        }

        TabBar {
            id: tabBar
            Layout.fillWidth: true
            Layout.leftMargin: 12
            Layout.rightMargin: 12
            background: Rectangle { color: "transparent" }

            Repeater {
                model: [
                    backend.i18n["settings.tab_general"],
                    backend.i18n["settings.tab_appearance"],
                    backend.i18n["settings.tab_dictation"],
                    backend.i18n["settings.tab_desktop"],
                    backend.i18n["settings.tab_account"]
                ]
                TabButton {
                    required property int index
                    required property string modelData
                    text: modelData
                    implicitHeight: 34
                    background: Rectangle {
                        color: parent.checked ? backend.theme.accentSoft : "transparent"
                        radius: 6
                        Rectangle {
                            visible: parent.parent.checked
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            height: 2
                            radius: 1
                            color: backend.theme.accent
                        }
                    }
                    contentItem: Text {
                        text: parent.text
                        color: parent.checked ? backend.theme.accent : backend.theme.textMuted
                        font.pixelSize: 12
                        font.weight: parent.checked ? Font.DemiBold : Font.Normal
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.topMargin: 4
            height: 1
            color: backend.theme.border
        }
    }

    contentItem: StackLayout {
        id: tabsStack
        currentIndex: tabBar.currentIndex

        // ── Tab 0: Général ──────────────────────────────────────────────
        ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 10

                Switch {
                    id: sandboxSwitch
                    Layout.fillWidth: true
                    checked: root._sandbox
                    text: backend.i18n["settings.sandbox"]
                }
                Switch {
                    id: closeTraySwitch
                    Layout.fillWidth: true
                    checked: root._closeTray
                    text: backend.i18n["settings.close_to_tray"]
                }
                Switch {
                    id: startMinSwitch
                    Layout.fillWidth: true
                    checked: root._startMin
                    text: backend.i18n["settings.start_minimized"]
                }
                Switch {
                    id: thinkSwitch
                    Layout.fillWidth: true
                    checked: root._showThinking
                    text: backend.i18n["settings.expand_thinking"]
                }
                Switch {
                    id: compactStepsSwitch
                    Layout.fillWidth: true
                    checked: root._compactSteps
                    text: backend.i18n["settings.compact_steps"]
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.topMargin: 6
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: cfgInfo.implicitHeight + 14
                    Text {
                        id: cfgInfo
                        anchors.fill: parent
                        anchors.margins: 7
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                        text: backend.i18n["settings.persistence_note"]
                    }
                }
            }
        }

        // ── Tab 1: Apparence ────────────────────────────────────────────
        ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text { text: backend.i18n["settings.language_label"]; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: backend.i18n["settings.language_desc"]; color: backend.theme.textMuted; font.pixelSize: 10 }
                    }
                    ComboBox {
                        id: languageBox
                        Layout.preferredWidth: 168
                        model: backend.languageOptions
                        textRole: "label"
                        valueRole: "code"
                        onActivated: {
                            var opts = backend.languageOptions || []
                            if (opts[currentIndex]) {
                                backend.setLanguage(opts[currentIndex].code)
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: backend.theme.border; opacity: 0.6 }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text { text: backend.i18n["settings.theme_label"]; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: backend.i18n["settings.theme_desc"]; color: backend.theme.textMuted; font.pixelSize: 10 }
                    }
                    ComboBox {
                        id: themeModeBox
                        Layout.preferredWidth: 168
                        model: [
                            backend.i18n["header.theme_auto"],
                            backend.i18n["header.theme_light"],
                            backend.i18n["header.theme_dark"]
                        ]
                        onActivated: {
                            var tmList = ["auto", "light", "dark"]
                            backend.setThemeMode(tmList[currentIndex] || "auto")
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: backend.theme.border; opacity: 0.6 }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { text: backend.i18n["settings.zoom_label"]; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                            Text { text: backend.i18n["settings.zoom_desc"]; color: backend.theme.textMuted; font.pixelSize: 10 }
                        }
                        SpinBox {
                            id: zoomSpin
                            from: 75
                            to: 150
                            stepSize: 5
                            value: root._uiZoom
                            textFromValue: function(value) { return value + " %" }
                            valueFromText: function(text) { return parseInt(text) || 100 }
                            onValueModified: {
                                zoomSlider.value = value
                                backend.setUiZoom(value)
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Slider {
                            id: zoomSlider
                            Layout.fillWidth: true
                            from: 75
                            to: 150
                            stepSize: 5
                            value: root._uiZoom
                            onMoved: {
                                var v = Math.round(value)
                                zoomSpin.value = v
                                backend.setUiZoom(v)
                            }
                        }
                        Button {
                            text: "100 %"
                            implicitHeight: 28
                            onClicked: {
                                zoomSlider.value = 100
                                zoomSpin.value = 100
                                backend.setUiZoom(100)
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: backend.theme.border; opacity: 0.6 }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text { text: backend.i18n["settings.font_size_label"]; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: backend.i18n["settings.font_size_desc"]; color: backend.theme.textMuted; font.pixelSize: 10 }
                    }
                    SpinBox {
                        id: fontSpin
                        from: 10
                        to: 24
                        value: root._fontSize
                    }
                }
            }
        }

        // ── Tab 2: Dictée vocale (Quick Write) ──────────────────────────
        ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text { text: backend.i18n["settings.dict_backend_label"]; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: backend.i18n["settings.dict_backend_desc"]; color: backend.theme.textMuted; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    }
                    ComboBox {
                        id: dictBackendBox
                        Layout.preferredWidth: 190
                        model: [
                            backend.i18n["settings.dict_backend_gemini"],
                            backend.i18n["settings.dict_backend_whisper"]
                        ]
                    }
                }

                Switch {
                    id: dictCleanupSwitch
                    Layout.fillWidth: true
                    checked: root._dictCleanup
                    text: backend.i18n["settings.dict_cleanup"]
                }

                Switch {
                    id: dictAutoPasteSwitch
                    Layout.fillWidth: true
                    checked: root._dictAutoPaste
                    text: backend.i18n["settings.dict_auto_paste"]
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text { Layout.fillWidth: true; text: backend.i18n["settings.dict_language_label"]; color: backend.theme.text; font.pixelSize: 12 }
                    ComboBox {
                        id: dictLangBox
                        Layout.preferredWidth: 168
                        model: [
                            backend.i18n["settings.dict_lang_auto"],
                            "Français", "English", "Deutsch", "Nederlands", "Español", "Português", "日本語", "繁體中文"
                        ]
                    }
                }

                // Whisper opt-in panel (only visible when Whisper selected)
                Rectangle {
                    Layout.fillWidth: true
                    visible: dictBackendBox.currentIndex === 1
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: whCol.implicitHeight + 16

                    ColumnLayout {
                        id: whCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 8
                        spacing: 7

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            text: {
                                var w = backend.dictationStatusMap && backend.dictationStatusMap.whisper
                                if (w && w.available) {
                                    return backend.i18n["settings.whisper_found"].replace("{kind}", w.kind).replace("{path}", w.path)
                                }
                                return backend.i18n["settings.whisper_missing"]
                            }
                            wrapMode: Text.Wrap
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text { text: backend.i18n["settings.whisper_cmd_label"]; color: backend.theme.textMuted; font.pixelSize: 11 }
                            TextField {
                                id: whisperCmdField
                                Layout.fillWidth: true
                                text: root._whisperCommand
                                placeholderText: "whisper-cli"
                                font.pixelSize: 11
                            }
                            Button {
                                text: backend.i18n["common.refresh"]
                                onClicked: backend.refreshDictationStatus()
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text { text: backend.i18n["settings.whisper_model_label"]; color: backend.theme.textMuted; font.pixelSize: 11 }
                            ComboBox {
                                id: whisperModelBox
                                Layout.fillWidth: true
                                model: ["tiny (~75 MB)", "base (~142 MB)", "small (~466 MB)", "medium (~1.5 GB)", "large-v3-turbo (~1.6 GB)"]
                            }
                            Button {
                                text: backend.whisperDownloading
                                    ? (backend.whisperDownloadProgress + "%")
                                    : backend.i18n["settings.whisper_download"]
                                enabled: !backend.whisperDownloading
                                onClicked: {
                                    var wmList = ["tiny", "base", "small", "medium", "large-v3-turbo"]
                                    backend.downloadWhisperModel(wmList[whisperModelBox.currentIndex] || "base")
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: Boolean(backend.whisperDownloadStatus)
                            text: backend.whisperDownloadStatus
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            wrapMode: Text.Wrap
                        }

                        Text {
                            Layout.fillWidth: true
                            text: backend.i18n["settings.whisper_note"]
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            wrapMode: Text.Wrap
                        }
                    }
                }

                // Injection & shortcuts status card
                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: injCol.implicitHeight + 14

                    ColumnLayout {
                        id: injCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        spacing: 4

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            wrapMode: Text.Wrap
                            text: {
                                var inj = backend.dictationStatusMap && backend.dictationStatusMap.injection
                                var det = (inj && inj.detail) ? inj.detail : "clipboard-only"
                                return backend.i18n["settings.dict_injection_status"].replace("{tool}", det)
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            wrapMode: Text.Wrap
                            text: backend.i18n["settings.dict_shortcuts"]
                                .replace("{dictate}", backend.settingsMap.dictation_shortcut_hint || "Meta+Alt+D")
                                .replace("{edit}", backend.settingsMap.dictation_edit_shortcut_hint || "Meta+Alt+E")
                        }
                    }
                }
            }
        }

        // ── Tab 3: Bureau ───────────────────────────────────────────────
        ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 10

                Switch {
                    id: notifSwitch
                    Layout.fillWidth: true
                    checked: root._notifications
                    text: backend.isKdeDesktop ? backend.i18n["settings.notifications_kde"] : backend.i18n["settings.notifications_generic"]
                }
                Switch {
                    id: permNotifSwitch
                    Layout.fillWidth: true
                    checked: root._notifyPerm
                    enabled: notifSwitch.checked
                    text: backend.i18n["settings.notify_perm"]
                }
                Switch {
                    id: finishNotifSwitch
                    Layout.fillWidth: true
                    checked: root._notifyFinish
                    enabled: notifSwitch.checked
                    text: backend.i18n["settings.notify_finish"]
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: backend.isKdeDesktop
                    Text { Layout.fillWidth: true; text: backend.i18n["settings.krunner_prefix"]; color: backend.theme.text }
                    TextField {
                        id: prefixField
                        Layout.preferredWidth: 120
                        text: root._krunnerPrefix
                        placeholderText: "gem"
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text { Layout.fillWidth: true; text: backend.i18n["settings.usage_interval"]; color: backend.theme.text }
                    SpinBox { id: usageSpin; from: 30; to: 900; stepSize: 30; value: root._usageInterval }
                }

                // Conditional desktop integration banner (hidden once fully installed)
                Rectangle {
                    Layout.fillWidth: true
                    visible: !backend.integrationsInstalled
                    radius: 8
                    color: backend.theme.accentSoft
                    border.color: backend.theme.accent
                    border.width: 1
                    implicitHeight: kdeInstRow.implicitHeight + 14

                    RowLayout {
                        id: kdeInstRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        spacing: 8

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 11
                            wrapMode: Text.Wrap
                            text: (backend.isKdeDesktop ? backend.i18n["settings.integ_incomplete_kde"] : backend.i18n["settings.integ_incomplete_generic"])
                                .replace("{count}", backend.integrationsMissing.length)
                        }

                        Button {
                            text: backend.integrationsInstalling
                                ? backend.i18n["common.installing"]
                                : (backend.isKdeDesktop ? backend.i18n["settings.integ_install_kde"] : backend.i18n["common.install"])
                            enabled: !backend.integrationsInstalling
                            onClicked: backend.installIntegrations()
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: hintText.implicitHeight + 14
                    Text {
                        id: hintText
                        anchors.fill: parent
                        anchors.margins: 7
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                        text: (backend.isKdeDesktop ? backend.i18n["settings.shortcuts_kde"] : backend.i18n["settings.shortcuts_generic"])
                            .replace("{hud}", backend.settingsMap.hud_shortcut_hint || "Meta+Shift+G")
                            .replace("{hudNew}", backend.settingsMap.hud_new_shortcut_hint || "Meta+Ctrl+G")
                    }
                }
            }
        }

        // ── Tab 4: Compte & MAJ ─────────────────────────────────────────
        ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 10

                // Google Account section
                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: accCol.implicitHeight + 14

                    ColumnLayout {
                        id: accCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: backend.accountEmail ? backend.i18n["settings.account_email"].replace("{email}", backend.accountEmail)
                                         : (backend.accountSignedIn ? backend.i18n["settings.account_connected"] : backend.i18n["settings.account_disconnected"])
                                    color: backend.theme.text
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideMiddle
                                }
                                Text {
                                    Layout.fillWidth: true
                                    visible: Boolean(backend.accountStatus) && backend.accountSwitching
                                    text: backend.accountStatus
                                    color: backend.theme.textMuted
                                    font.pixelSize: 10
                                    wrapMode: Text.Wrap
                                }
                            }
                            Button {
                                text: backend.accountSwitching ? backend.i18n["settings.switching"] : backend.i18n["common.switch"]
                                enabled: !backend.accountSwitching
                                onClicked: backend.switchAccount()
                            }
                            Button {
                                text: backend.i18n["common.logout"]
                                enabled: !backend.accountSwitching && backend.accountSignedIn
                                onClicked: backend.logoutAccount()
                            }
                        }
                    }
                }

                // Goomini AppImage self-update section
                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: gemUpdCol.implicitHeight + 14

                    ColumnLayout {
                        id: gemUpdCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: "Goomini v" + backend.appVersion
                                color: backend.theme.text
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                            ComboBox {
                                id: updateChannelBox
                                Layout.preferredWidth: 110
                                model: [
                                    backend.i18n["settings.channel_auto"],
                                    backend.i18n["settings.channel_stable"],
                                    backend.i18n["settings.channel_unstable"]
                                ]
                            }
                        }

                        Switch {
                            id: autoCheckUpdSwitch
                            checked: root._checkUpdates
                            text: backend.i18n["settings.auto_check_updates"]
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: backend.appUpdateStatus || (backend.isRunningAppImage ? backend.i18n["common.ready"] : backend.i18n["settings.repo_mode"])
                                color: backend.theme.textMuted
                                font.pixelSize: 10
                                wrapMode: Text.Wrap
                            }
                            Button {
                                text: backend.appUpdateChecking ? backend.i18n["common.checking"] : backend.i18n["common.check"]
                                enabled: !backend.appUpdateChecking && !backend.appUpdateDownloading
                                onClicked: backend.checkForUpdates(true)
                            }
                            Button {
                                visible: backend.appUpdateAvailable && !backend.appUpdateReady && backend.isRunningAppImage
                                text: backend.appUpdateDownloading ? (backend.appUpdateProgress + "%") : backend.i18n["common.install"]
                                enabled: !backend.appUpdateDownloading
                                onClicked: backend.downloadAndInstallUpdate()
                            }
                            Button {
                                visible: backend.appUpdateReady
                                text: backend.i18n["common.restart"]
                                onClicked: backend.restartForUpdate()
                            }
                        }
                    }
                }

                // agy-cli update section
                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surfaceAlt
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: updCol.implicitHeight + 16

                    ColumnLayout {
                        id: updCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 8
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    text: "agy-cli : " + (backend.agyVersion || "?")
                                    color: backend.theme.text
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    visible: Boolean(backend.agyUpdateStatus)
                                    text: backend.agyUpdateStatus
                                    color: backend.theme.textMuted
                                    font.pixelSize: 11
                                }
                            }
                            Button {
                                text: backend.agyUpdating ? backend.i18n["settings.updating_agy"] : backend.i18n["settings.update_agy"]
                                enabled: !backend.agyUpdating
                                onClicked: backend.updateAgy()
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            visible: Boolean(backend.agyUpdateLog)
                            radius: 6
                            color: backend.theme.codeBg
                            border.color: backend.theme.border
                            border.width: 1
                            implicitHeight: Math.min(110, updLogText.implicitHeight + 10)
                            clip: true

                            Flickable {
                                anchors.fill: parent
                                anchors.margins: 5
                                contentWidth: width
                                contentHeight: updLogText.implicitHeight
                                clip: true

                                TextEdit {
                                    id: updLogText
                                    width: parent.width
                                    readOnly: true
                                    selectByMouse: true
                                    wrapMode: TextEdit.WrapAnywhere
                                    text: backend.agyUpdateLog
                                    color: backend.theme.textMuted
                                    font.family: "monospace"
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
