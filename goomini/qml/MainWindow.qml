import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ApplicationWindow {
    id: win
    objectName: "mainWindow"
    width: 1180
    height: 780
    minimumWidth: 820
    minimumHeight: 540
    title: "Goomini — " + backend.currentSessionTitle
    color: backend.theme.windowBg
    visible: false
    property bool _stateReady: false
    readonly property bool sidebarCollapsed: backend.settingsMap.sidebar_collapsed === true

    Timer {
        id: saveWinStateTimer
        interval: 400
        repeat: false
        onTriggered: {
            if (!win._stateReady || !win.visible) return
            var isMax = win.visibility === Window.Maximized
            backend.saveWindowState(Math.round(win.x), Math.round(win.y), Math.round(win.width), Math.round(win.height), isMax)
        }
    }

    onXChanged: if (_stateReady && visible) saveWinStateTimer.restart()
    onYChanged: if (_stateReady && visible) saveWinStateTimer.restart()
    onWidthChanged: if (_stateReady && visible) saveWinStateTimer.restart()
    onHeightChanged: if (_stateReady && visible) saveWinStateTimer.restart()
    onVisibilityChanged: if (_stateReady && visible && visibility !== Window.Minimized) saveWinStateTimer.restart()

    Shortcut {
        sequence: "Ctrl+B"
        context: Qt.WindowShortcut
        onActivated: backend.updateSettings({ sidebar_collapsed: !win.sidebarCollapsed })
    }
    Shortcut {
        sequence: "Ctrl++"
        context: Qt.WindowShortcut
        onActivated: backend.adjustUiZoom(5)
    }
    Shortcut {
        sequence: "Ctrl+="
        context: Qt.WindowShortcut
        onActivated: backend.adjustUiZoom(5)
    }
    Shortcut {
        sequence: "Ctrl+-"
        context: Qt.WindowShortcut
        onActivated: backend.adjustUiZoom(-5)
    }
    Shortcut {
        sequence: "Ctrl+0"
        context: Qt.WindowShortcut
        onActivated: backend.setUiZoom(100)
    }

    palette.window: backend.theme.windowBg
    palette.windowText: backend.theme.text
    palette.base: backend.theme.surface
    palette.text: backend.theme.text
    palette.button: backend.theme.card
    palette.buttonText: backend.theme.text
    palette.highlight: backend.theme.accent
    palette.highlightedText: "#ffffff"

    function formatDuration(sec) {
        var m = Math.floor(sec / 60)
        var s = sec % 60
        return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s
    }

    function sendCurrentPrompt() {
        var txt = promptInput.text.trim()
        if (!txt && backend.attachments.length === 0) return
        promptInput.text = ""
        backend.sendPrompt(txt)
    }

    function sendCurrentPromptImmediate() {
        var txt = promptInput.text.trim()
        if (!txt && backend.attachments.length === 0) return
        promptInput.text = ""
        backend.sendPromptImmediate(txt)
    }

    Connections {
        target: backend
        function onScrollToBottom() {
            Qt.callLater(function() {
                if (messagesView.count > 0) {
                    messagesView.positionViewAtEnd()
                }
            })
        }
        function onErrorToast(title, body) {
            toastTitle.text = title
            toastBody.text = body
            toastRect.visible = true
            toastTimer.restart()
        }
        function onRequestPromoteMemory(title, body) {
            promoteMemoryDialog.openWith(title, body)
        }
        function onRequestWebTransferDialog(briefText) {
            webTransferDialog.openWith(briefText)
        }
        function onRequestInsertDraft(draftText, isHud) {
            if (isHud) return
            promptInput.text = promptInput.text.trim()
                ? (promptInput.text + "\n\n" + draftText)
                : draftText
            promptInput.forceActiveFocus()
            promptInput.cursorPosition = promptInput.text.length
        }
    }

    FolderDialog {
        id: folderDialog
        title: "Choisir un dossier projet"
        onAccepted: backend.setProjectDirectory(selectedFolder.toString())
    }

    FileDialog {
        id: fileDialog
        title: "Joindre un ou plusieurs fichiers"
        fileMode: FileDialog.OpenFiles
        onAccepted: {
            for (var i = 0; i < selectedFiles.length; i++) {
                backend.addAttachment(selectedFiles[i].toString())
            }
        }
    }

    SettingsDialog {
        id: settingsDialog
    }

    MemoryDialog {
        id: memoryDialog
    }

    Dialog {
        id: webTransferDialog
        title: "Transférer vers Gemini Web (Chat)"
        width: 580
        height: 440
        modal: true
        anchors.centerIn: Overlay.overlay

        function openWith(briefText) {
            webBriefArea.text = briefText || ""
            open()
            Qt.callLater(function() {
                webBriefArea.forceActiveFocus()
            })
        }

        background: Rectangle {
            radius: 10
            color: backend.theme.card
            border.color: backend.theme.border
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 8

            Text {
                Layout.fillWidth: true
                text: "Vérifiez et modifiez ce brief avant copie : les appels d'outils, journaux bruts, pièces jointes et secrets évidents sont exclus. (Pensez que Klipper garde l'historique du presse-papiers.)"
                color: backend.theme.textMuted
                font.pixelSize: 11
                wrapMode: Text.Wrap
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: webBriefArea
                    color: backend.theme.text
                    font.pixelSize: 12
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    background: Rectangle {
                        radius: 6
                        color: backend.theme.surface
                        border.color: webBriefArea.activeFocus ? backend.theme.accent : backend.theme.border
                        border.width: 1
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Button {
                    text: "Annuler"
                    onClicked: webTransferDialog.close()
                }
                Item { Layout.fillWidth: true }
                Button {
                    text: "Copier seul"
                    onClicked: {
                        backend.copyBriefOnly(webBriefArea.text)
                        webTransferDialog.close()
                    }
                }
                Button {
                    text: "Copier & ouvrir Gemini Web"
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
                    onClicked: {
                        backend.copyBriefAndOpenWeb(webBriefArea.text)
                        webTransferDialog.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: promoteMemoryDialog
        title: "Promouvoir en mémoire"
        width: 540
        height: 430
        modal: true
        anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Cancel | Dialog.Save

        readonly property var targetOptions: [
            { value: "knowledge", label: "Note globale (knowledge/)" },
            { value: "system_rule", label: "Règle globale (config/rules/)" },
            { value: "project_rule", label: "Règle projet (.agents/rules/)" }
        ]
        readonly property var triggerOptions: [
            { value: "model_decision", label: "Auto selon le contexte (model_decision)" },
            { value: "always_on", label: "Toujours active (always_on)" },
            { value: "manual", label: "Manuelle (manual)" }
        ]

        function openWith(suggestedTitle, rawBody) {
            promoteTitleField.text = suggestedTitle || ""
            promoteBodyArea.text = rawBody || ""
            promoteTargetBox.currentIndex = 0
            promoteTriggerBox.currentIndex = 0
            open()
            Qt.callLater(function() {
                promoteTitleField.forceActiveFocus()
                promoteTitleField.selectAll()
            })
        }

        onAccepted: {
            var tgt = targetOptions[Math.max(0, promoteTargetBox.currentIndex)].value
            var trig = triggerOptions[Math.max(0, promoteTriggerBox.currentIndex)].value
            var path = backend.promoteToMemory(
                promoteTitleField.text.trim(),
                promoteBodyArea.text,
                tgt,
                trig,
                promoteTitleField.text.trim()
            )
            if (path && !memoryDialog.opened) {
                // Keep quiet: controller emits confirmation toast.
            }
        }

        background: Rectangle {
            radius: 10
            color: backend.theme.card
            border.color: backend.theme.border
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 8

            Text {
                text: "Titre (nom de la note ou règle) :"
                color: backend.theme.textMuted
                font.pixelSize: 11
            }
            TextField {
                id: promoteTitleField
                Layout.fillWidth: true
                color: backend.theme.text
                font.pixelSize: 13
                placeholderText: "Ex. Accès SSH Jonsbo"
                background: Rectangle {
                    radius: 6
                    color: backend.theme.surface
                    border.color: promoteTitleField.activeFocus ? backend.theme.accent : backend.theme.border
                    border.width: 1
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    Text {
                        text: "Destination :"
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                    }
                    ComboBox {
                        id: promoteTargetBox
                        Layout.fillWidth: true
                        model: promoteMemoryDialog.targetOptions
                        textRole: "label"
                        valueRole: "value"
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: promoteTargetBox.currentIndex !== 0
                    spacing: 3
                    Text {
                        text: "Déclenchement :"
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                    }
                    ComboBox {
                        id: promoteTriggerBox
                        Layout.fillWidth: true
                        model: promoteMemoryDialog.triggerOptions
                        textRole: "label"
                        valueRole: "value"
                    }
                }
            }

            Text {
                text: "Contenu Markdown à mémoriser (modifiable avant enregistrement) :"
                color: backend.theme.textMuted
                font.pixelSize: 11
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: promoteBodyArea
                    color: backend.theme.text
                    font.pixelSize: 12
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    background: Rectangle {
                        radius: 6
                        color: backend.theme.surface
                        border.color: promoteBodyArea.activeFocus ? backend.theme.accent : backend.theme.border
                        border.width: 1
                    }
                }
            }
        }
    }

    Dialog {
        id: renameDialog
        title: "Renommer la conversation"
        width: 420
        modal: true
        anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Cancel | Dialog.Ok

        property string targetSessionId: ""

        function openFor(sessionId, currentTitle) {
            targetSessionId = sessionId
            renameField.text = currentTitle
            open()
            Qt.callLater(function() {
                renameField.forceActiveFocus()
                renameField.selectAll()
            })
        }

        onAccepted: {
            if (targetSessionId && renameField.text.trim()) {
                backend.renameConversation(targetSessionId, renameField.text.trim())
            }
        }

        background: Rectangle {
            radius: 10
            color: backend.theme.card
            border.color: backend.theme.border
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 8
            Text {
                text: "Nouveau titre :"
                color: backend.theme.textMuted
                font.pixelSize: 12
            }
            TextField {
                id: renameField
                Layout.fillWidth: true
                color: backend.theme.text
                font.pixelSize: 13
                onAccepted: renameDialog.accept()
                background: Rectangle {
                    radius: 6
                    color: backend.theme.surface
                    border.color: renameField.activeFocus ? backend.theme.accent : backend.theme.border
                    border.width: 1
                }
            }
        }
    }

    Dialog {
        id: installDialog
        title: backend.isKdeDesktop ? "Installer l'intégration KDE ?" : "Installer l'intégration bureau ?"
        width: 460
        modal: true
        anchors.centerIn: Overlay.overlay
        closePolicy: Dialog.CloseOnEscape

        background: Rectangle {
            radius: 12
            color: backend.theme.card
            border.color: backend.theme.accent
            border.width: 1
        }

        header: Rectangle {
            implicitHeight: 46
            color: "transparent"
            Text {
                anchors.left: parent.left
                anchors.leftMargin: 18
                anchors.verticalCenter: parent.verticalCenter
                text: backend.isKdeDesktop
                    ? "Installer l'intégration KDE Plasma ?"
                    : (backend.desktopEnvironment === "gnome"
                        ? "Installer l'intégration GNOME ?"
                        : "Installer l'intégration bureau ?")
                color: backend.theme.text
                font.pixelSize: 15
                font.weight: Font.Bold
            }
        }

        contentItem: ColumnLayout {
            spacing: 10
            Text {
                Layout.fillWidth: true
                color: backend.theme.text
                font.pixelSize: 12
                wrapMode: Text.Wrap
                text: backend.isKdeDesktop
                    ? "Goomini n'est pas encore complètement intégré à votre bureau KDE. Voulez-vous installer maintenant les composants utilisateur (sans modifier le système) ?"
                    : "Goomini n'est pas encore complètement intégré à votre bureau. Voulez-vous installer maintenant les composants utilisateur (sans modifier le système) ?"
            }
            Rectangle {
                Layout.fillWidth: true
                radius: 8
                color: backend.theme.surfaceAlt
                implicitHeight: missingLbl.implicitHeight + 14
                Text {
                    id: missingLbl
                    anchors.fill: parent
                    anchors.margins: 7
                    color: backend.theme.textMuted
                    font.pixelSize: 11
                    wrapMode: Text.Wrap
                    text: "Manquants (" + backend.integrationsMissing.length + ") : " + backend.integrationsMissing.join(", ")
                }
            }
            Text {
                Layout.fillWidth: true
                color: backend.theme.textMuted
                font.pixelSize: 11
                wrapMode: Text.Wrap
                text: backend.isKdeDesktop
                    ? "Raccourcis activés : Meta+Shift+G (HUD) et Meta+Ctrl+G (Nouvelle discussion), plugin KRunner, menus Dolphin et Plasmoid."
                    : "Composants installés : lanceur ~/.local/bin/goomini, icône, entrées d'application (dont HUD) et service systemd --user."
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Button {
                    text: "Ne plus demander"
                    onClicked: {
                        backend.dismissInstallPrompt()
                        installDialog.close()
                    }
                }
                Item { Layout.fillWidth: true }
                Button {
                    text: "Plus tard"
                    onClicked: installDialog.close()
                }
                Button {
                    text: backend.integrationsInstalling ? "Installation…" : "Installer"
                    enabled: !backend.integrationsInstalling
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
                    onClicked: {
                        backend.installIntegrations()
                        installDialog.close()
                    }
                }
            }
        }
    }

    Component.onCompleted: {
        if (backend.shouldPromptInstall) {
            installPromptTimer.start()
        }
    }

    Timer {
        id: installPromptTimer
        interval: 600
        repeat: false
        onTriggered: {
            if (backend.shouldPromptInstall && win.visible) {
                installDialog.open()
            }
        }
    }

    onVisibleChanged: {
        if (visible && backend.shouldPromptInstall && !installDialog.opened) {
            installPromptTimer.start()
        }
    }

    Item {
        id: uiRoot
        width: parent.width / backend.uiScale
        height: parent.height / backend.uiScale
        scale: backend.uiScale
        transformOrigin: Item.TopLeft

        UsagePopover {
            id: usagePopover
            x: 16
            y: Math.max(16, uiRoot.height - height - 64)
        }

        RowLayout {
            anchors.fill: parent
            spacing: 0

        // ── Sidebar (collapsible to icon rail with hover tooltips) ──────
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: win.sidebarCollapsed ? 52 : 276
            color: backend.theme.sidebar
            clip: true

            Behavior on Layout.preferredWidth {
                NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
            }

            // Collapsed icon-only rail
            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 10
                anchors.bottomMargin: 10
                anchors.leftMargin: 6
                anchors.rightMargin: 6
                spacing: 8
                visible: win.sidebarCollapsed

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Déplier le panneau latéral (Ctrl+B)"
                    onClicked: backend.updateSettings({ sidebar_collapsed: false })
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "sidebar"; size: 17; color: backend.theme.text }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    width: 28
                    height: 28
                    radius: 8
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "#4285f4" }
                        GradientStop { position: 1.0; color: "#8e44ad" }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: "✦"
                        color: "#ffffff"
                        font.pixelSize: 15
                        font.weight: Font.Bold
                    }
                    ToolTip.visible: railBrandHover.containsMouse
                    ToolTip.delay: 250
                    ToolTip.text: "Goomini" + (backend.accountEmail ? ("\n" + backend.accountEmail) : "")
                    MouseArea {
                        id: railBrandHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: backend.updateSettings({ sidebar_collapsed: false })
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Nouvelle conversation"
                    onClicked: backend.newConversation()
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                    }
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "plus"; size: 17; color: "#ffffff" }
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    enabled: !backend.accountSwitching
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: backend.accountEmail
                        ? ("Changer de compte (" + backend.accountEmail + ")")
                        : "Se connecter / changer de compte Google"
                    onClicked: backend.switchAccount()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "switch"; size: 16; color: backend.theme.textMuted }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Ouvrir le HUD rapide"
                    onClicked: backend.requestShowHud()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "hud"; size: 16; color: backend.theme.textMuted }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    width: 36
                    height: 30
                    radius: 7
                    color: railQuotaMouse.containsMouse ? backend.theme.cardHover : backend.theme.surface
                    border.color: backend.theme.border
                    border.width: 1
                    ToolTip.visible: railQuotaMouse.containsMouse
                    ToolTip.delay: 250
                    ToolTip.text: "Quota 5h : " + (backend.quota5hPercent >= 0 ? backend.quota5hPercent + "%" : "—")
                        + " · Sem. : " + (backend.quotaWeeklyPercent >= 0 ? backend.quotaWeeklyPercent + "%" : "—")
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: backend.quota5hPercent >= 0 ? (backend.quota5hPercent + "%") : "—"
                            color: backend.theme.text
                            font.pixelSize: 9
                            font.weight: Font.Bold
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            width: 24
                            height: 3
                            radius: 2
                            color: backend.theme.surfaceAlt
                            Rectangle {
                                height: parent.height
                                radius: 2
                                width: parent.width * Math.max(0, Math.min(1, backend.quota5hPercent / 100.0))
                                color: backend.quota5hPercent < 15 ? backend.theme.danger
                                     : backend.quota5hPercent < 35 ? backend.theme.warning
                                     : backend.theme.accent
                            }
                        }
                    }
                    MouseArea {
                        id: railQuotaMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            backend.refreshUsage()
                            usagePopover.open()
                        }
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Dossier projet : " + backend.currentCwd
                    onClicked: folderDialog.open()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "folder"; size: 16; color: backend.theme.accent }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Actualiser les conversations"
                    onClicked: backend.refreshConversations()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "refresh"; size: 15; color: backend.theme.text }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Mémoire & Règles agy (Système + Projet)"
                    onClicked: memoryDialog.open()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "brain"; size: 16; color: backend.theme.text }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                ToolButton {
                    Layout.alignment: Qt.AlignHCenter
                    implicitWidth: 34
                    implicitHeight: 34
                    ToolTip.visible: hovered
                    ToolTip.delay: 250
                    ToolTip.text: "Paramètres"
                    onClicked: settingsDialog.open()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "settings"; size: 16; color: backend.theme.text }
                    }
                    background: Rectangle {
                        radius: 8
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }
            }

            // Expanded full sidebar
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 10
                visible: !win.sidebarCollapsed

                // Brand header
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Rectangle {
                        width: 28
                        height: 28
                        radius: 8
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#4285f4" }
                            GradientStop { position: 1.0; color: "#8e44ad" }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: "✦"
                            color: "#ffffff"
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Text {
                            text: "Goomini"
                            color: backend.theme.text
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }
                        Text {
                            Layout.fillWidth: true
                            text: backend.accountEmail || backend.tierName || "agy-cli ACP"
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            elide: Text.ElideMiddle
                        }
                    }

                    ToolButton {
                        implicitWidth: 28
                        implicitHeight: 28
                        enabled: !backend.accountSwitching
                        ToolTip.visible: hovered
                        ToolTip.text: backend.accountEmail
                            ? ("Changer de compte (" + backend.accountEmail + ")")
                            : "Se connecter / changer de compte Google"
                        onClicked: backend.switchAccount()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "switch"; size: 15; color: backend.theme.textMuted }
                        }
                    }

                    ToolButton {
                        implicitWidth: 28
                        implicitHeight: 28
                        ToolTip.visible: hovered
                        ToolTip.text: "Ouvrir le HUD rapide"
                        onClicked: backend.requestShowHud()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "hud"; size: 15; color: backend.theme.textMuted }
                        }
                    }

                    ToolButton {
                        implicitWidth: 28
                        implicitHeight: 28
                        ToolTip.visible: hovered
                        ToolTip.text: "Replier le panneau latéral (Ctrl+B)"
                        onClicked: backend.updateSettings({ sidebar_collapsed: true })
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "sidebar"; size: 15; color: backend.theme.textMuted }
                        }
                    }
                }

                // New conversation button
                Button {
                    Layout.fillWidth: true
                    height: 36
                    text: "+ Nouvelle conversation"
                    onClicked: backend.newConversation()
                    background: Rectangle {
                        radius: 8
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

                // Search input
                TextField {
                    id: searchInput
                    Layout.fillWidth: true
                    placeholderText: "Rechercher…"
                    placeholderTextColor: backend.theme.textMuted
                    color: backend.theme.text
                    font.pixelSize: 12
                    onTextChanged: backend.filterConversations(text)
                    background: Rectangle {
                        radius: 8
                        color: backend.theme.surface
                        border.color: searchInput.activeFocus ? backend.theme.accent : backend.theme.border
                        border.width: 1
                    }
                }

                // Conversation list
                ListView {
                    id: convList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 3
                    model: backend.conversationsModel

                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    delegate: Rectangle {
                        id: convItem
                        required property string sessionId
                        required property string title
                        required property string cwd
                        required property bool isActive
                        required property bool isBusy
                        required property int queuedCount

                        width: convList.width
                        height: 46
                        radius: 8
                        color: convItem.isActive ? backend.theme.accentSoft : (itemMouse.containsMouse ? backend.theme.cardHover : "transparent")

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 6
                            spacing: 6

                            Rectangle {
                                visible: convItem.isBusy
                                width: 7
                                height: 7
                                radius: 4
                                color: backend.theme.accent
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: convItem.title
                                    color: backend.theme.text
                                    font.pixelSize: 12
                                    font.weight: convItem.isActive ? Font.DemiBold : Font.Normal
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: (convItem.isBusy ? "En cours · " : "") + (convItem.cwd ? convItem.cwd.split("/").pop() : "")
                                    color: convItem.isBusy ? backend.theme.accent : backend.theme.textMuted
                                    font.pixelSize: 10
                                    elide: Text.ElideLeft
                                }
                            }

                            Rectangle {
                                visible: convItem.queuedCount > 0
                                radius: 6
                                color: backend.theme.accentSoft
                                border.color: backend.theme.accent
                                border.width: 1
                                implicitWidth: qBadgeLbl.implicitWidth + 8
                                implicitHeight: 16
                                Text {
                                    id: qBadgeLbl
                                    anchors.centerIn: parent
                                    text: "+" + convItem.queuedCount
                                    color: backend.theme.accent
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                }
                            }

                            ToolButton {
                                visible: itemMouse.containsMouse || convItem.isActive
                                implicitWidth: 22
                                implicitHeight: 22
                                ToolTip.visible: hovered
                                ToolTip.text: "Forker la conversation (/fork)"
                                onClicked: backend.forkConversation(convItem.sessionId)
                                contentItem: Item {
                                    IconGlyph {
                                        anchors.centerIn: parent
                                        name: "fork"
                                        size: 12
                                        color: parent.parent.hovered ? backend.theme.accent : backend.theme.textMuted
                                    }
                                }
                                background: Rectangle {
                                    radius: 4
                                    color: parent.hovered ? backend.theme.accentSoft : "transparent"
                                }
                            }

                            ToolButton {
                                visible: itemMouse.containsMouse || convItem.isActive
                                implicitWidth: 22
                                implicitHeight: 22
                                text: "✎"
                                ToolTip.visible: hovered
                                ToolTip.text: "Renommer"
                                onClicked: renameDialog.openFor(convItem.sessionId, convItem.title)
                                contentItem: Text {
                                    text: parent.text
                                    color: backend.theme.textMuted
                                    font.pixelSize: 12
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                background: Rectangle {
                                    radius: 4
                                    color: parent.hovered ? backend.theme.accentSoft : "transparent"
                                }
                            }

                            ToolButton {
                                visible: itemMouse.containsMouse || convItem.isActive
                                implicitWidth: 22
                                implicitHeight: 22
                                text: "×"
                                ToolTip.visible: hovered
                                ToolTip.text: "Supprimer"
                                onClicked: backend.deleteConversation(convItem.sessionId)
                                contentItem: Text {
                                    text: parent.text
                                    color: backend.theme.textMuted
                                    font.pixelSize: 14
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                background: Rectangle {
                                    radius: 4
                                    color: parent.hovered ? backend.theme.danger : "transparent"
                                }
                            }
                        }

                        MouseArea {
                            id: itemMouse
                            anchors.fill: parent
                            anchors.rightMargin: 78
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: backend.openConversation(convItem.sessionId)
                        }
                    }
                }

                // Bottom sidebar bar: Quota + Folder + Settings
                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: backend.theme.surface
                    border.color: backend.theme.border
                    border.width: 1
                    implicitHeight: quotaCol.implicitHeight + 14

                    ColumnLayout {
                        id: quotaCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: "Quota 5h : " + (backend.quota5hPercent >= 0 ? backend.quota5hPercent + "%" : "—")
                                color: backend.theme.text
                                font.pixelSize: 11
                                font.weight: Font.Medium
                            }
                            Text {
                                text: "Sem. " + (backend.quotaWeeklyPercent >= 0 ? backend.quotaWeeklyPercent + "%" : "—")
                                color: backend.theme.textMuted
                                font.pixelSize: 10
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 5
                            radius: 3
                            color: backend.theme.surfaceAlt
                            Rectangle {
                                height: parent.height
                                radius: 3
                                width: parent.width * Math.max(0, Math.min(1, backend.quota5hPercent / 100.0))
                                color: backend.quota5hPercent < 15 ? backend.theme.danger
                                     : backend.quota5hPercent < 35 ? backend.theme.warning
                                     : backend.theme.accent
                            }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            backend.refreshUsage()
                            usagePopover.open()
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Button {
                        Layout.fillWidth: true
                        ToolTip.visible: hovered
                        ToolTip.text: backend.currentCwd
                        onClicked: folderDialog.open()
                        background: Rectangle {
                            radius: 6
                            color: parent.hovered ? backend.theme.cardHover : backend.theme.surface
                            border.color: backend.theme.border
                            border.width: 1
                        }
                        contentItem: RowLayout {
                            spacing: 6
                            IconGlyph { name: "folder"; size: 14; color: backend.theme.accent }
                            Text {
                                Layout.fillWidth: true
                                text: backend.currentCwdShort
                                color: backend.theme.text
                                font.pixelSize: 11
                                elide: Text.ElideMiddle
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }

                    ToolButton {
                        implicitWidth: 32
                        implicitHeight: 32
                        ToolTip.visible: hovered
                        ToolTip.text: "Actualiser les conversations"
                        onClicked: backend.refreshConversations()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "refresh"; size: 15; color: backend.theme.text }
                        }
                    }

                    ToolButton {
                        implicitWidth: 32
                        implicitHeight: 32
                        ToolTip.visible: hovered
                        ToolTip.text: "Mémoire & Règles agy (Système + Projet)"
                        onClicked: memoryDialog.open()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "brain"; size: 16; color: backend.theme.text }
                        }
                    }

                    ToolButton {
                        implicitWidth: 32
                        implicitHeight: 32
                        ToolTip.visible: hovered
                        ToolTip.text: "Paramètres"
                        onClicked: settingsDialog.open()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "settings"; size: 16; color: backend.theme.text }
                        }
                    }
                }
            }
        }

        // Sidebar divider
        Rectangle {
            Layout.fillHeight: true
            width: 1
            color: backend.theme.border
        }

        // ── Main Content ─────────────────────────────────────────────────
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                // Top header bar
                Rectangle {
                    Layout.fillWidth: true
                    height: 52
                    color: backend.theme.windowBg

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 16
                        anchors.rightMargin: 14
                        spacing: 10

                        // Status dot
                        Rectangle {
                            width: 9
                            height: 9
                            radius: 5
                            color: backend.pendingPermissionCount > 0 ? backend.theme.warning
                                 : !backend.connected ? backend.theme.danger
                                 : backend.busy ? backend.theme.accent
                                 : backend.theme.success
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Text {
                                Layout.fillWidth: true
                                text: backend.currentSessionTitle
                                color: backend.theme.text
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: backend.currentSessionId ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onDoubleClicked: {
                                        if (backend.currentSessionId) {
                                            renameDialog.openFor(backend.currentSessionId, backend.currentSessionTitle)
                                        }
                                    }
                                }
                            }
                            Text {
                                text: backend.statusText
                                color: backend.theme.textMuted
                                font.pixelSize: 10
                            }
                        }

                        Button {
                            visible: !backend.connected
                            text: "Reconnecter"
                            onClicked: backend.reconnect()
                        }

                        ToolButton {
                            visible: Boolean(backend.currentSessionId)
                            implicitWidth: 30
                            implicitHeight: 30
                            ToolTip.visible: hovered
                            ToolTip.text: "Forker cette conversation (/fork)"
                            onClicked: backend.forkConversation()
                            contentItem: Item {
                                IconGlyph { anchors.centerIn: parent; name: "fork"; size: 15; color: backend.theme.text }
                            }
                        }

                        ToolButton {
                            implicitWidth: 30
                            implicitHeight: 30
                            ToolTip.visible: hovered
                            ToolTip.text: "Mode Chat (Gemini Web) & transfert de contexte"
                            onClicked: webChatMenu.open()
                            contentItem: Item {
                                IconGlyph { anchors.centerIn: parent; name: "globe"; size: 15; color: backend.theme.text }
                            }
                            Menu {
                                id: webChatMenu
                                popupType: Popup.Window
                                MenuItem {
                                    text: "Ouvrir Gemini Web (fenêtre PWA)"
                                    onTriggered: backend.openGeminiWeb()
                                }
                                MenuItem {
                                    text: "Transférer cette Task → Gemini Web…"
                                    onTriggered: backend.prepareTaskToWebBrief()
                                }
                                MenuSeparator {}
                                MenuItem {
                                    text: "Importer le presse-papiers Web → brouillon (Task courante)"
                                    onTriggered: backend.importWebClipboardToDraft("current", false)
                                }
                                MenuItem {
                                    text: "Importer le presse-papiers Web → nouvelle Task"
                                    onTriggered: backend.importWebClipboardToDraft("new", false)
                                }
                            }
                        }

                        ToolButton {
                            implicitWidth: 30
                            implicitHeight: 30
                            readonly property bool isCompact: backend.settingsMap.compact_tool_steps !== false
                            ToolTip.visible: hovered
                            ToolTip.text: isCompact
                                ? "Étapes : mode compact (progression + légende) — cliquer pour afficher toutes les étapes"
                                : "Étapes : mode détaillé — cliquer pour masquer les étapes (progression seule)"
                            onClicked: backend.updateSettings({ compact_tool_steps: !isCompact })
                            contentItem: Item {
                                IconGlyph {
                                    anchors.centerIn: parent
                                    name: parent.parent.isCompact ? "compact" : "detailed"
                                    size: 16
                                    color: parent.parent.isCompact ? backend.theme.accent : backend.theme.textMuted
                                }
                            }
                        }

                        ToolButton {
                            implicitWidth: 30
                            implicitHeight: 30
                            readonly property string activeThemeMode: backend.themeMode
                            ToolTip.visible: hovered
                            ToolTip.text: activeThemeMode === "light"
                                ? "Thème : Clair (cliquer pour changer)"
                                : (activeThemeMode === "dark"
                                    ? "Thème : Sombre (cliquer pour changer)"
                                    : "Thème : Auto / système (cliquer pour changer)")
                            onClicked: themeModeMenu.open()
                            contentItem: Item {
                                IconGlyph {
                                    anchors.centerIn: parent
                                    name: parent.parent.activeThemeMode === "light" ? "sun"
                                        : (parent.parent.activeThemeMode === "dark" ? "moon" : "theme_auto")
                                    size: 15
                                    color: backend.theme.text
                                }
                            }
                            Menu {
                                id: themeModeMenu
                                popupType: Popup.Window
                                MenuItem {
                                    text: (backend.themeMode === "auto" ? "✓ " : "   ") + "Auto (système)"
                                    onTriggered: backend.setThemeMode("auto")
                                }
                                MenuItem {
                                    text: (backend.themeMode === "light" ? "✓ " : "   ") + "Clair"
                                    onTriggered: backend.setThemeMode("light")
                                }
                                MenuItem {
                                    text: (backend.themeMode === "dark" ? "✓ " : "   ") + "Sombre"
                                    onTriggered: backend.setThemeMode("dark")
                                }
                            }
                        }

                        ToolButton {
                            implicitWidth: 30
                            implicitHeight: 30
                            ToolTip.visible: hovered
                            ToolTip.text: "Basculer en fenêtre flottante"
                            onClicked: backend.demoteMainToHud()
                            contentItem: Item {
                                IconGlyph { anchors.centerIn: parent; name: "float"; size: 15; color: backend.theme.text }
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: backend.theme.border
                }

                // Conditional AppImage remote update available banner
                Rectangle {
                    Layout.fillWidth: true
                    visible: !backend.appUpdateReady && backend.appUpdateAvailable && !backend.appUpdateDismissed
                    color: backend.theme.accentSoft
                    implicitHeight: updAvailRow.implicitHeight + 12

                    RowLayout {
                        id: updAvailRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 16
                        anchors.rightMargin: 10
                        spacing: 10

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            text: backend.appUpdateDownloading
                                ? ("Téléchargement de Goomini " + backend.appUpdateVersion + "… " + backend.appUpdateProgress + "%")
                                : ("Nouvelle version Goomini disponible : " + backend.appUpdateVersion)
                        }

                        Button {
                            visible: backend.isRunningAppImage
                            text: backend.appUpdateDownloading ? (backend.appUpdateProgress + "%") : "Mettre à jour"
                            enabled: !backend.appUpdateDownloading
                            background: Rectangle {
                                radius: 6
                                color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                            }
                            contentItem: Text {
                                text: parent.text
                                color: "#ffffff"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: backend.downloadAndInstallUpdate()
                        }

                        Button {
                            visible: !backend.isRunningAppImage && Boolean(backend.appUpdateHtmlUrl)
                            text: "Voir la release"
                            onClicked: Qt.openUrlExternally(backend.appUpdateHtmlUrl)
                        }

                        ToolButton {
                            visible: !backend.appUpdateDownloading
                            text: "×"
                            implicitWidth: 24
                            implicitHeight: 24
                            onClicked: backend.dismissAppUpdate()
                        }
                    }
                }

                // Conditional AppImage update banner (visible when $APPIMAGE changes on disk)
                Rectangle {
                    Layout.fillWidth: true
                    visible: backend.appUpdateReady
                    color: Qt.rgba(0.15, 0.68, 0.38, 0.22)
                    implicitHeight: updReadyRow.implicitHeight + 12

                    RowLayout {
                        id: updReadyRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 16
                        anchors.rightMargin: 14
                        spacing: 10

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            text: "Nouvelle version de l'AppImage détectée — redémarrez pour l'appliquer."
                        }

                        Button {
                            text: "Redémarrer"
                            background: Rectangle {
                                radius: 6
                                color: backend.theme.success
                            }
                            contentItem: Text {
                                text: parent.text
                                color: "#ffffff"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: backend.restartForUpdate()
                        }
                    }
                }

                // Conditional KDE integration banner (only visible when not fully installed)
                Rectangle {
                    Layout.fillWidth: true
                    visible: !backend.integrationsInstalled
                    color: backend.theme.accentSoft
                    implicitHeight: integRow.implicitHeight + 12

                    RowLayout {
                        id: integRow
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 16
                        anchors.rightMargin: 14
                        spacing: 10

                        Text {
                            Layout.fillWidth: true
                            color: backend.theme.text
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            text: backend.isKdeDesktop
                                ? ("Intégration KDE incomplète (" + backend.integrationsMissing.length + " élément(s) manquant(s) : raccourcis, KRunner, Dolphin, Plasmoid)")
                                : ("Intégration bureau incomplète (" + backend.integrationsMissing.length + " élément(s) manquant(s) : lanceur, entrées bureau, systemd)")
                        }

                        Button {
                            text: backend.integrationsInstalling
                                ? "Installation…"
                                : (backend.isKdeDesktop ? "Installer l'intégration KDE" : "Installer l'intégration")
                            enabled: !backend.integrationsInstalling
                            ToolTip.visible: hovered
                            ToolTip.text: "Éléments manquants : " + backend.integrationsMissing.join(", ")
                            background: Rectangle {
                                radius: 6
                                color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                            }
                            contentItem: Text {
                                text: parent.text
                                color: "#ffffff"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: backend.installIntegrations()
                        }
                    }
                }

                // Chat area
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    // Empty state welcome
                    ColumnLayout {
                        anchors.centerIn: parent
                        visible: messagesView.count === 0
                        width: Math.min(540, parent.width - 48)
                        spacing: 16

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "✦ Goomini"
                            color: backend.theme.text
                            font.pixelSize: 28
                            font.weight: Font.Bold
                        }

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: (backend.isKdeDesktop
                                ? "Gemini intégré nativement à KDE Plasma 6 via agy-cli (ACP)."
                                : (backend.desktopEnvironment === "gnome"
                                    ? "Gemini intégré à GNOME via agy-cli (ACP)."
                                    : "Gemini intégré à votre bureau Linux via agy-cli (ACP)."))
                                + "\nGlissez-déposez des fichiers ici ou choisissez une action rapide."
                            color: backend.theme.textMuted
                            font.pixelSize: 13
                            wrapMode: Text.Wrap
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 10
                            rowSpacing: 10

                            Repeater {
                                model: [
                                    { icon: "camera", label: "Capturer l'écran", action: "shot" },
                                    { icon: "clipboard", label: "Analyser le presse-papiers", action: "clip" },
                                    { icon: "mic", label: "Dictée vocale", action: "mic" },
                                    { icon: "folder", label: "Ouvrir un projet", action: "dir" }
                                ]
                                Rectangle {
                                    Layout.fillWidth: true
                                    required property var modelData
                                    height: 44
                                    radius: 10
                                    color: cardMouse.containsMouse ? backend.theme.cardHover : backend.theme.card
                                    border.color: backend.theme.border
                                    border.width: 1
                                    RowLayout {
                                        anchors.centerIn: parent
                                        spacing: 8
                                        IconGlyph { name: modelData.icon; size: 16; color: backend.theme.accent }
                                        Text {
                                            text: modelData.label
                                            color: backend.theme.text
                                            font.pixelSize: 12
                                            font.weight: Font.Medium
                                        }
                                    }
                                    MouseArea {
                                        id: cardMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (modelData.action === "shot") backend.captureScreenshot("region", "main")
                                            else if (modelData.action === "clip") backend.attachClipboard("main")
                                            else if (modelData.action === "mic") backend.toggleVoiceRecording("main")
                                            else if (modelData.action === "dir") folderDialog.open()
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Messages ListView
                    ListView {
                        id: messagesView
                        anchors.fill: parent
                        anchors.leftMargin: 20
                        anchors.rightMargin: 20
                        anchors.topMargin: 12
                        anchors.bottomMargin: 8
                        visible: count > 0
                        clip: true
                        spacing: 6
                        model: backend.messagesModel

                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                        delegate: MessageDelegate {}
                    }

                    // Drag & Drop overlay
                    DropArea {
                        id: dropArea
                        anchors.fill: parent
                        onDropped: (drop) => {
                            if (drop.hasUrls) {
                                for (var i = 0; i < drop.urls.length; i++) {
                                    backend.addAttachment(drop.urls[i].toString())
                                }
                            }
                        }
                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 12
                            visible: dropArea.containsDrag
                            radius: 12
                            color: Qt.rgba(0.24, 0.68, 0.91, 0.14)
                            border.color: backend.theme.accent
                            border.width: 2
                            Text {
                                anchors.centerIn: parent
                                text: "Déposez vos fichiers pour les joindre à Gemini"
                                color: backend.theme.accent
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                }

                // Permission card
                PermissionCard {
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    Layout.rightMargin: 20
                    Layout.bottomMargin: 8
                    permission: backend.pendingPermission
                }

                // Composer
                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 16
                    Layout.rightMargin: 16
                    Layout.bottomMargin: 14
                    radius: 12
                    color: backend.theme.card
                    border.color: promptInput.activeFocus ? backend.theme.accent : backend.theme.border
                    border.width: 1
                    implicitHeight: composerCol.implicitHeight + 16

                    ColumnLayout {
                        id: composerCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 8
                        spacing: 8

                        // Attachment chips
                        Flow {
                            Layout.fillWidth: true
                            visible: backend.attachments.length > 0
                            spacing: 6

                            Repeater {
                                model: backend.attachments
                                Rectangle {
                                    required property int index
                                    required property var modelData
                                    radius: 6
                                    color: backend.theme.surfaceAlt
                                    border.color: backend.theme.border
                                    border.width: 1
                                    implicitWidth: chipRow.implicitWidth + 14
                                    implicitHeight: 24

                                    RowLayout {
                                        id: chipRow
                                        anchors.centerIn: parent
                                        spacing: 6
                                        Text {
                                            text: (modelData.kind === "image" ? "🖼 " : modelData.kind === "audio" ? "🎙 " : "📎 ") + (modelData.name || "fichier")
                                            color: backend.theme.text
                                            font.pixelSize: 11
                                        }
                                        Text {
                                            text: "×"
                                            color: backend.theme.textMuted
                                            font.pixelSize: 13
                                            MouseArea {
                                                anchors.fill: parent
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: backend.removeAttachment(index)
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Recording banner
                        Rectangle {
                            Layout.fillWidth: true
                            visible: backend.isRecording && backend.recordingTarget === "main"
                            radius: 8
                            color: Qt.rgba(0.85, 0.27, 0.33, 0.16)
                            border.color: backend.theme.danger
                            border.width: 1
                            height: 32

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 6
                                spacing: 8
                                Rectangle { width: 8; height: 8; radius: 4; color: backend.theme.danger }
                                Text {
                                    Layout.fillWidth: true
                                    text: "Enregistrement vocal… " + win.formatDuration(backend.recordingSeconds)
                                    color: backend.theme.text
                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                }
                                Button { text: "Annuler"; onClicked: backend.cancelVoiceRecording() }
                                Button { text: "Joindre"; onClicked: backend.toggleVoiceRecording("main") }
                            }
                        }

                        // Queued messages waiting for the active turn to finish (with instant push option)
                        Rectangle {
                            Layout.fillWidth: true
                            visible: backend.queuedCount > 0
                            radius: 8
                            color: backend.theme.surfaceAlt
                            border.color: backend.theme.accent
                            border.width: 1
                            implicitHeight: queueCol.implicitHeight + 12

                            ColumnLayout {
                                id: queueCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 6
                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text {
                                        Layout.fillWidth: true
                                        text: "File d'attente (" + backend.queuedCount + ") — envoyé dès la fin du tour"
                                        color: backend.theme.accent
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                    }
                                }

                                Repeater {
                                    model: backend.queuedMessages
                                    Rectangle {
                                        Layout.fillWidth: true
                                        required property int index
                                        required property var modelData
                                        radius: 6
                                        color: backend.theme.surface
                                        border.color: backend.theme.border
                                        border.width: 1
                                        implicitHeight: qRow.implicitHeight + 10

                                        RowLayout {
                                            id: qRow
                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.verticalCenter: parent.verticalCenter
                                            anchors.leftMargin: 8
                                            anchors.rightMargin: 6
                                            spacing: 6

                                            Text {
                                                text: "#" + (index + 1)
                                                color: backend.theme.textMuted
                                                font.pixelSize: 10
                                                font.weight: Font.Bold
                                            }

                                            Text {
                                                Layout.fillWidth: true
                                                text: (modelData.text || "(Pièce jointe)")
                                                    + (modelData.attachmentCount > 0 ? (" [" + modelData.attachmentCount + " PJ]") : "")
                                                color: backend.theme.text
                                                font.pixelSize: 11
                                                maximumLineCount: 2
                                                elide: Text.ElideRight
                                                wrapMode: Text.Wrap
                                            }

                                            Button {
                                                implicitHeight: 24
                                                text: "Pousser"
                                                ToolTip.visible: hovered
                                                ToolTip.text: "Pousser immédiatement dans le tour en cours"
                                                onClicked: backend.pushQueuedNow(modelData.id)
                                                background: Rectangle {
                                                    radius: 5
                                                    color: parent.hovered ? backend.theme.accentHover : backend.theme.accentSoft
                                                    border.color: backend.theme.accent
                                                    border.width: 1
                                                }
                                                contentItem: Text {
                                                    text: parent.text
                                                    color: parent.hovered ? "#ffffff" : backend.theme.accent
                                                    font.pixelSize: 10
                                                    font.weight: Font.DemiBold
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                            }

                                            ToolButton {
                                                implicitWidth: 22
                                                implicitHeight: 22
                                                text: "✎"
                                                ToolTip.visible: hovered
                                                ToolTip.text: "Remettre dans la zone de saisie"
                                                onClicked: {
                                                    var restored = backend.popQueuedToEditor(modelData.id)
                                                    if (restored) {
                                                        promptInput.text = promptInput.text
                                                            ? (promptInput.text + "\n" + restored)
                                                            : restored
                                                        promptInput.forceActiveFocus()
                                                    }
                                                }
                                                contentItem: Text {
                                                    text: parent.text
                                                    color: backend.theme.textMuted
                                                    font.pixelSize: 11
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                            }

                                            ToolButton {
                                                implicitWidth: 22
                                                implicitHeight: 22
                                                text: "×"
                                                ToolTip.visible: hovered
                                                ToolTip.text: "Retirer de la file"
                                                onClicked: backend.removeQueuedMessage(modelData.id)
                                                contentItem: Text {
                                                    text: parent.text
                                                    color: backend.theme.textMuted
                                                    font.pixelSize: 13
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Prompt textarea
                        ScrollView {
                            Layout.fillWidth: true
                            Layout.maximumHeight: 150
                            Layout.minimumHeight: 44

                            TextArea {
                                id: promptInput
                                placeholderText: backend.busy
                                    ? "Réponse en cours… Entrée : mettre en file · Ctrl+Entrée : pousser immédiatement"
                                    : "Écrivez à Gemini… (Entrée pour envoyer, Maj+Entrée pour une ligne)"
                                placeholderTextColor: backend.theme.textMuted
                                color: backend.theme.text
                                wrapMode: TextEdit.Wrap
                                font.pixelSize: backend.settingsMap.font_size || 13
                                selectByMouse: true
                                background: null

                                Keys.onPressed: (event) => {
                                    if (event.matches(StandardKey.Paste) && backend.pasteImageFromClipboard("main")) {
                                        event.accepted = true
                                    }
                                }

                                Keys.onReturnPressed: (event) => {
                                    if (event.modifiers & Qt.ShiftModifier) {
                                        event.accepted = false
                                    } else if (backend.busy && (event.modifiers & Qt.ControlModifier)) {
                                        event.accepted = true
                                        win.sendCurrentPromptImmediate()
                                    } else {
                                        event.accepted = true
                                        win.sendCurrentPrompt()
                                    }
                                }
                            }
                        }

                        // Bottom action bar
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            ToolButton {
                                implicitWidth: 34
                                implicitHeight: 32
                                ToolTip.visible: hovered
                                ToolTip.text: "Joindre un fichier"
                                onClicked: fileDialog.open()
                                contentItem: Item {
                                    IconGlyph { anchors.centerIn: parent; name: "attach"; size: 17; color: backend.theme.text }
                                }
                            }
                            ToolButton {
                                implicitWidth: 34
                                implicitHeight: 32
                                ToolTip.visible: hovered
                                ToolTip.text: "Capture d'écran (Spectacle)"
                                onClicked: shotMenu.open()
                                contentItem: Item {
                                    IconGlyph { anchors.centerIn: parent; name: "camera"; size: 17; color: backend.theme.text }
                                }
                                Menu {
                                    id: shotMenu
                                    MenuItem { text: "Région"; onTriggered: backend.captureScreenshot("region", "main") }
                                    MenuItem { text: "Fenêtre active"; onTriggered: backend.captureScreenshot("active", "main") }
                                    MenuItem { text: "Plein écran"; onTriggered: backend.captureScreenshot("full", "main") }
                                }
                            }
                            ToolButton {
                                implicitWidth: 34
                                implicitHeight: 32
                                ToolTip.visible: hovered
                                ToolTip.text: "Joindre le presse-papiers Wayland"
                                onClicked: backend.attachClipboard("main")
                                contentItem: Item {
                                    IconGlyph { anchors.centerIn: parent; name: "clipboard"; size: 17; color: backend.theme.text }
                                }
                            }
                            ToolButton {
                                implicitWidth: 34
                                implicitHeight: 32
                                readonly property bool recActive: backend.isRecording && backend.recordingTarget === "main"
                                ToolTip.visible: hovered
                                ToolTip.text: "Dictée vocale (PipeWire)"
                                onClicked: backend.toggleVoiceRecording("main")
                                contentItem: Item {
                                    IconGlyph {
                                        anchors.centerIn: parent
                                        name: parent.parent.recActive ? "stop" : "mic"
                                        size: 17
                                        color: parent.parent.recActive ? backend.theme.danger : backend.theme.text
                                    }
                                }
                            }

                            // Subtle divider before inline model / effort / mode selectors
                            Rectangle {
                                width: 1
                                height: 16
                                color: backend.theme.border
                                opacity: 0.7
                            }

                            CompactSelectPill {
                                iconName: "spark"
                                options: backend.modelOptions
                                currentValue: backend.currentModel
                                placeholder: "Modèle"
                                tooltipText: "Modèle actif"
                                maxLabelWidth: 136
                                onOptionSelected: (val) => backend.setModel(val)
                            }

                            CompactSelectPill {
                                iconName: "brain"
                                options: backend.effortOptions
                                currentValue: backend.currentEffort
                                placeholder: "Réflexion"
                                tooltipText: "Niveau de réflexion"
                                maxLabelWidth: 74
                                onOptionSelected: (val) => backend.setEffort(val)
                            }

                            CompactSelectPill {
                                iconName: "shield"
                                options: backend.modeOptions
                                currentValue: backend.currentMode
                                placeholder: "Auto"
                                tooltipText: "Mode de permission"
                                accentHighlight: backend.currentMode !== "default"
                                maxLabelWidth: 96
                                onOptionSelected: (val) => backend.setMode(val)
                            }

                            Item { Layout.fillWidth: true }

                            Button {
                                visible: backend.busy
                                text: "Arrêter"
                                onClicked: backend.cancelPrompt()
                                background: Rectangle {
                                    radius: 8
                                    color: backend.theme.danger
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

                            Button {
                                visible: backend.busy && (promptInput.text.trim().length > 0 || backend.attachments.length > 0)
                                text: "Pousser"
                                enabled: backend.connected
                                ToolTip.visible: hovered
                                ToolTip.text: "Pousser immédiatement dans le tour en cours (Ctrl+Entrée)"
                                onClicked: win.sendCurrentPromptImmediate()
                                background: Rectangle {
                                    radius: 8
                                    color: parent.hovered ? backend.theme.accentSoft : backend.theme.surfaceAlt
                                    border.color: backend.theme.accent
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: backend.theme.accent
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }

                            Button {
                                visible: backend.busy
                                text: "En file"
                                enabled: backend.connected && (promptInput.text.trim().length > 0 || backend.attachments.length > 0)
                                ToolTip.visible: hovered
                                ToolTip.text: "Ajouter à la file d'attente (Entrée)"
                                onClicked: win.sendCurrentPrompt()
                                background: Rectangle {
                                    radius: 8
                                    color: !parent.enabled ? backend.theme.surfaceAlt
                                         : (parent.hovered ? backend.theme.accentHover : backend.theme.accent)
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: parent.enabled ? "#ffffff" : backend.theme.textMuted
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }

                            Button {
                                visible: !backend.busy
                                text: "Envoyer"
                                enabled: backend.connected
                                onClicked: win.sendCurrentPrompt()
                                background: Rectangle {
                                    radius: 8
                                    color: !parent.enabled ? backend.theme.surfaceAlt
                                         : (parent.hovered ? backend.theme.accentHover : backend.theme.accent)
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
                }
            }

            // Toast notification banner
            Rectangle {
                id: toastRect
                visible: false
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 16
                width: Math.min(340, parent.width - 32)
                radius: 8
                color: backend.theme.card
                border.color: backend.theme.accent
                border.width: 1
                implicitHeight: toastCol.implicitHeight + 16

                ColumnLayout {
                    id: toastCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 8
                    spacing: 2
                    Text {
                        id: toastTitle
                        Layout.fillWidth: true
                        color: backend.theme.text
                        font.pixelSize: 12
                        font.weight: Font.Bold
                    }
                    Text {
                        id: toastBody
                        Layout.fillWidth: true
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                }

                Timer {
                    id: toastTimer
                    interval: 4500
                    onTriggered: toastRect.visible = false
                }
            }
        }
    }
    } // end uiRoot
}
