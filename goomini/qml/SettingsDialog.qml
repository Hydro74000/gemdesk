import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    title: "Paramètres Goomini"
    width: 500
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
        _fontSize = s.font_size || 13
        _usageInterval = s.usage_refresh_seconds || 120
        _checkUpdates = s.check_updates_enabled !== false
        _updateChannel = s.update_channel || "auto"
        var chList = ["auto", "stable", "unstable"]
        var ci = chList.indexOf(_updateChannel)
        updateChannelBox.currentIndex = ci >= 0 ? ci : 0
    }

    onAccepted: {
        var chList = ["auto", "stable", "unstable"]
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

    header: Rectangle {
        implicitHeight: 44
        color: "transparent"
        Text {
            anchors.left: parent.left
            anchors.leftMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            text: "Paramètres Goomini"
            color: backend.theme.text
            font.pixelSize: 15
            font.weight: Font.Bold
        }
    }

    contentItem: ColumnLayout {
        spacing: 10

        Switch {
            id: sandboxSwitch
            checked: root._sandbox
            text: "Mode sandbox terminal (`agy acp --sandbox`)"
        }
        Switch {
            id: notifSwitch
            checked: root._notifications
            text: backend.isKdeDesktop ? "Notifications bureau KDE" : "Notifications bureau"
        }
        Switch {
            id: permNotifSwitch
            checked: root._notifyPerm
            enabled: notifSwitch.checked
            text: "Notifier les demandes de permission"
        }
        Switch {
            id: finishNotifSwitch
            checked: root._notifyFinish
            enabled: notifSwitch.checked
            text: "Notifier la fin de génération en arrière-plan"
        }
        Switch {
            id: closeTraySwitch
            checked: root._closeTray
            text: "Réduire dans la barre système à la fermeture"
        }
        Switch {
            id: startMinSwitch
            checked: root._startMin
            text: "Démarrer réduit dans la barre système"
        }
        Switch {
            id: thinkSwitch
            checked: root._showThinking
            text: "Déplier le bloc de raisonnement par défaut"
        }
        Switch {
            id: compactStepsSwitch
            checked: root._compactSteps
            text: "Mode compact pour les étapes (progression + légende)"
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
            Text { Layout.fillWidth: true; text: "Taille du texte"; color: backend.theme.text }
            SpinBox { id: fontSpin; from: 11; to: 20; value: root._fontSize }
        }

        RowLayout {
            Layout.fillWidth: true
            Text { Layout.fillWidth: true; text: "Actualisation quota (sec)"; color: backend.theme.text }
            SpinBox { id: usageSpin; from: 30; to: 900; stepSize: 30; value: root._usageInterval }
        }

        // ── Conditional KDE integration button (hidden once fully installed) ──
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

        // ── Google Account section (official agy login/logout) ──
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

        // ── Goomini AppImage self-update section ──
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

        // ── agy-cli update section ──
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

        Rectangle {
            Layout.fillWidth: true
            radius: 8
            color: backend.theme.surfaceAlt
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
