import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    title: "Paramètres Goomini"
    width: 540
    height: Math.min(500, Math.max(400, (parent ? parent.height - 48 : 480)))
    modal: true
    anchors.centerIn: Overlay.overlay
    standardButtons: Dialog.Cancel | Dialog.Save

    property bool _sandbox: false
    property bool _notifications: true
    property bool _notifyPerm: true
    property bool _notifyFinish: true
    property bool _startMin: false
    property bool _closeTray: true
    property bool _showThinking: false
    property bool _compactSteps: true
    property string _krunnerPrefix: "gem"
    property string _themeMode: "auto"
    property int _uiZoom: 100
    property int _fontSize: 13
    property int _usageInterval: 120
    property bool _checkUpdates: true
    property string _updateChannel: "auto"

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
        _themeMode = s.theme_mode || "auto"
        _uiZoom = s.ui_zoom || 100
        _fontSize = s.font_size || 13
        _usageInterval = s.usage_refresh_seconds || 120
        _checkUpdates = s.check_updates_enabled !== false
        _updateChannel = s.update_channel || "auto"

        var chList = ["auto", "stable", "unstable"]
        var ci = chList.indexOf(_updateChannel)
        updateChannelBox.currentIndex = ci >= 0 ? ci : 0

        var tmList = ["auto", "light", "dark"]
        var ti = tmList.indexOf(_themeMode)
        themeModeBox.currentIndex = ti >= 0 ? ti : 0

        zoomSlider.value = _uiZoom
        zoomSpin.value = _uiZoom
        fontSpin.value = _fontSize
        usageSpin.value = _usageInterval
    }

    onAccepted: {
        var chList = ["auto", "stable", "unstable"]
        var tmList = ["auto", "light", "dark"]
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
            theme_mode: tmList[themeModeBox.currentIndex] || "auto",
            ui_zoom: zoomSpin.value,
            font_size: fontSpin.value,
            usage_refresh_seconds: usageSpin.value,
            check_updates_enabled: autoCheckUpdSwitch.checked,
            update_channel: chList[updateChannelBox.currentIndex] || "auto"
        })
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
                text: "Paramètres Goomini"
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
                model: ["Général", "Apparence", "Bureau", "Compte & MAJ"]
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
                    text: "Mode sandbox terminal (agy acp --sandbox)"
                }
                Switch {
                    id: closeTraySwitch
                    Layout.fillWidth: true
                    checked: root._closeTray
                    text: "Réduire dans la barre système à la fermeture"
                }
                Switch {
                    id: startMinSwitch
                    Layout.fillWidth: true
                    checked: root._startMin
                    text: "Démarrer réduit dans la barre système"
                }
                Switch {
                    id: thinkSwitch
                    Layout.fillWidth: true
                    checked: root._showThinking
                    text: "Déplier le bloc de raisonnement par défaut"
                }
                Switch {
                    id: compactStepsSwitch
                    Layout.fillWidth: true
                    checked: root._compactSteps
                    text: "Mode compact pour les étapes (progression + légende)"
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
                        text: "Les paramètres et l'état de la fenêtre (taille, position, panneau latéral replié, thème, zoom) sont sauvegardés automatiquement dans ~/.config/goomini/settings.json."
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
                        Text { text: "Thème de l'interface"; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: "Auto suit votre thème KDE / GNOME"; color: backend.theme.textMuted; font.pixelSize: 10 }
                    }
                    ComboBox {
                        id: themeModeBox
                        Layout.preferredWidth: 160
                        model: ["Auto (système)", "Clair", "Sombre"]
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
                            Text { text: "Zoom d'interface"; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                            Text { text: "Raccourcis : Ctrl++ / Ctrl+- / Ctrl+0"; color: backend.theme.textMuted; font.pixelSize: 10 }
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
                        Text { text: "Taille du texte des messages"; color: backend.theme.text; font.pixelSize: 12; font.weight: Font.Medium }
                        Text { text: "Indépendant du zoom global (10–24 px)"; color: backend.theme.textMuted; font.pixelSize: 10 }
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

        // ── Tab 2: Bureau ───────────────────────────────────────────────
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
                    text: backend.isKdeDesktop ? "Notifications bureau KDE" : "Notifications bureau"
                }
                Switch {
                    id: permNotifSwitch
                    Layout.fillWidth: true
                    checked: root._notifyPerm
                    enabled: notifSwitch.checked
                    text: "Notifier les demandes de permission"
                }
                Switch {
                    id: finishNotifSwitch
                    Layout.fillWidth: true
                    checked: root._notifyFinish
                    enabled: notifSwitch.checked
                    text: "Notifier la fin de génération en arrière-plan"
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: backend.isKdeDesktop
                    Text { Layout.fillWidth: true; text: "Préfixe KRunner"; color: backend.theme.text }
                    TextField {
                        id: prefixField
                        Layout.preferredWidth: 120
                        text: root._krunnerPrefix
                        placeholderText: "gem"
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text { Layout.fillWidth: true; text: "Actualisation quota (sec)"; color: backend.theme.text }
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
                            text: (backend.isKdeDesktop ? "Intégration KDE incomplète (" : "Intégration bureau incomplète (")
                                + backend.integrationsMissing.length + " manquant(s))."
                        }

                        Button {
                            text: backend.integrationsInstalling
                                ? "Installation…"
                                : (backend.isKdeDesktop ? "Installer KDE" : "Installer")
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
                        text: backend.isKdeDesktop
                            ? ("Raccourcis globaux KDE :\n• HUD (reprendre) : Goomini HUD (" + (backend.settingsMap.hud_shortcut_hint || "Meta+Shift+G") + ")\n• HUD (nouvelle conv.) : Goomini HUD (Nouvelle) (" + (backend.settingsMap.hud_new_shortcut_hint || "Meta+Ctrl+G") + ")\nConfigurables dans Configuration du système → Raccourcis.")
                            : ("Raccourcis globaux :\n• HUD (reprendre) : goomini --toggle-hud (" + (backend.settingsMap.hud_shortcut_hint || "Meta+Shift+G") + ")\n• HUD (nouvelle conv.) : goomini --toggle-hud-new (" + (backend.settingsMap.hud_new_shortcut_hint || "Meta+Ctrl+G") + ")\nConfigurables dans Paramètres → Clavier → Raccourcis personnalisés.")
                    }
                }
            }
        }

        // ── Tab 3: Compte & MAJ ─────────────────────────────────────────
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
                                    text: backend.accountEmail ? ("Compte : " + backend.accountEmail)
                                         : (backend.accountSignedIn ? "Compte : connecté" : "Compte : non connecté")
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
                                text: backend.accountSwitching ? "En cours…" : "Changer"
                                enabled: !backend.accountSwitching
                                onClicked: backend.switchAccount()
                            }
                            Button {
                                text: "Déconnexion"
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
                                model: ["Auto", "Stable", "Unstable"]
                            }
                        }

                        Switch {
                            id: autoCheckUpdSwitch
                            checked: root._checkUpdates
                            text: "Vérifier les mises à jour automatiquement"
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: backend.appUpdateStatus || (backend.isRunningAppImage ? "Prêt" : "Mode dépôt (git)")
                                color: backend.theme.textMuted
                                font.pixelSize: 10
                                wrapMode: Text.Wrap
                            }
                            Button {
                                text: backend.appUpdateChecking ? "Vérification…" : "Vérifier"
                                enabled: !backend.appUpdateChecking && !backend.appUpdateDownloading
                                onClicked: backend.checkForUpdates(true)
                            }
                            Button {
                                visible: backend.appUpdateAvailable && !backend.appUpdateReady && backend.isRunningAppImage
                                text: backend.appUpdateDownloading ? (backend.appUpdateProgress + "%") : "Installer"
                                enabled: !backend.appUpdateDownloading
                                onClicked: backend.downloadAndInstallUpdate()
                            }
                            Button {
                                visible: backend.appUpdateReady
                                text: "Redémarrer"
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
                                text: backend.agyUpdating ? "Mise à jour…" : "Mettre à jour agy"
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
