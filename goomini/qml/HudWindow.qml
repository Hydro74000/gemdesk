import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Window {
    id: hud
    objectName: "hudWindow"
    property int expandedWidth: 780
    property int expandedHeight: 620
    property int compactWidth: 740

    width: backend.hudExpanded ? expandedWidth : compactWidth
    height: backend.hudExpanded ? expandedHeight : Math.max(82, Math.round(container.implicitHeight * backend.uiScale) + 6)
    minimumWidth: 520
    minimumHeight: backend.hudExpanded ? 320 : 72
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window
    visible: false
    title: "Goomini HUD — " + backend.currentSessionTitle

    Timer {
        id: saveHudStateTimer
        interval: 400
        repeat: false
        onTriggered: {
            if (hud.visible && backend.hudExpanded) {
                backend.saveHudState(Math.round(hud.width), Math.round(hud.height))
            }
        }
    }
    onWidthChanged: if (visible && backend.hudExpanded) { expandedWidth = width; saveHudStateTimer.restart() }
    onHeightChanged: if (visible && backend.hudExpanded) { expandedHeight = height; saveHudStateTimer.restart() }

    onVisibleChanged: {
        if (visible) {
            hudInput.forceActiveFocus()
            if (backend.hudExpanded && hudMessagesView.count > 0) {
                Qt.callLater(function() { hudMessagesView.positionViewAtEnd() })
            }
        }
    }

    Connections {
        target: backend
        function onScrollToBottom() {
            if (hud.visible && backend.hudExpanded && hudMessagesView.count > 0) {
                Qt.callLater(function() { hudMessagesView.positionViewAtEnd() })
            }
        }
        function onRequestInsertDraft(draftText, isHud) {
            if (!isHud) return
            hudInput.text = hudInput.text.trim()
                ? (hudInput.text + "\n\n" + draftText)
                : draftText
            hudInput.forceActiveFocus()
        }
    }

    function submit() {
        var txt = hudInput.text.trim()
        if (!txt && backend.hudAttachments.length === 0) return
        hudInput.text = ""
        backend.sendHudPrompt(txt)
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut
        onActivated: hud.hide()
    }

    Shortcut {
        sequence: "Ctrl+N"
        context: Qt.WindowShortcut
        onActivated: backend.openHudNewConversation()
    }

    Shortcut {
        sequence: "Ctrl+Shift+M"
        context: Qt.WindowShortcut
        onActivated: backend.promoteHudToMain()
    }

    Rectangle {
        id: container
        width: parent.width / backend.uiScale
        height: backend.hudExpanded ? (parent.height / backend.uiScale) : implicitHeight
        scale: backend.uiScale
        transformOrigin: Item.TopLeft
        radius: 14
        color: backend.theme.card
        border.color: backend.theme.accent
        border.width: 1.5
        implicitHeight: col.implicitHeight + 20

        ColumnLayout {
            id: col
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 10
            height: backend.hudExpanded ? Math.max(0, container.height - 20) : implicitHeight
            spacing: 8

            // ── Draggable header (visible in expanded floating chat mode) ──
            Rectangle {
                Layout.fillWidth: true
                visible: backend.hudExpanded
                height: 32
                radius: 8
                color: backend.theme.surfaceAlt

                MouseArea {
                    anchors.fill: parent
                    onPressed: hud.startSystemMove()
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 4
                    spacing: 8

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: backend.pendingPermissionCount > 0 ? backend.theme.warning
                             : !backend.connected ? backend.theme.danger
                             : backend.busy ? backend.theme.accent
                             : backend.theme.success
                    }

                    Text {
                        Layout.fillWidth: true
                        text: backend.currentSessionTitle + " · " + backend.currentCwdShort
                        color: backend.theme.text
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }

                    ToolButton {
                        visible: Boolean(backend.currentSessionId)
                        implicitWidth: 26
                        implicitHeight: 26
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["header.fork_tooltip"]
                        onClicked: backend.forkConversation()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "fork"; size: 13; color: backend.theme.text }
                        }
                    }
                    ToolButton {
                        implicitWidth: 26
                        implicitHeight: 26
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["header.web_tooltip"]
                        onClicked: hudWebMenu.open()
                        contentItem: Item {
                            IconGlyph { anchors.centerIn: parent; name: "globe"; size: 14; color: backend.theme.text }
                        }
                        Menu {
                            id: hudWebMenu
                            popupType: Popup.Window
                            MenuItem {
                                text: backend.i18n["header.web_open"]
                                onTriggered: backend.openGeminiWeb()
                            }
                            MenuItem {
                                text: backend.i18n["header.web_transfer"]
                                onTriggered: backend.prepareTaskToWebBrief()
                            }
                            MenuSeparator {}
                            MenuItem {
                                text: backend.i18n["hud.web_import_current"]
                                onTriggered: backend.importWebClipboardToDraft("current", true)
                            }
                            MenuItem {
                                text: backend.i18n["hud.web_import_new"]
                                onTriggered: backend.importWebClipboardToDraft("new", true)
                            }
                        }
                    }
                    ToolButton {
                        implicitWidth: 26
                        implicitHeight: 26
                        text: "+"
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["hud.new_tooltip"]
                        onClicked: backend.openHudNewConversation()
                    }
                    ToolButton {
                        implicitWidth: 26
                        implicitHeight: 26
                        text: "⤡"
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["hud.collapse_tooltip"]
                        onClicked: {
                            hud.expandedWidth = hud.width
                            hud.expandedHeight = hud.height
                            backend.saveHudState(Math.round(hud.width), Math.round(hud.height))
                            backend.setHudExpanded(false)
                        }
                    }
                    ToolButton {
                        implicitWidth: 26
                        implicitHeight: 26
                        text: "↗"
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["hud.promote_tooltip"]
                        onClicked: backend.promoteHudToMain()
                    }
                    ToolButton {
                        implicitWidth: 26
                        implicitHeight: 26
                        text: "×"
                        ToolTip.visible: hovered
                        ToolTip.text: backend.i18n["hud.hide_tooltip"]
                        onClicked: hud.hide()
                    }
                }
            }

            // ── Full multi-turn conversation list (expanded floating mode) ──
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: backend.hudExpanded
                radius: 10
                color: backend.theme.surface
                border.color: backend.theme.border
                border.width: 1
                clip: true

                Text {
                    anchors.centerIn: parent
                    visible: hudMessagesView.count === 0
                    text: backend.i18n["hud.empty"]
                    color: backend.theme.textMuted
                    font.pixelSize: 12
                }

                ListView {
                    id: hudMessagesView
                    anchors.fill: parent
                    anchors.margins: 10
                    clip: true
                    spacing: 6
                    model: backend.messagesModel
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: MessageDelegate {}
                }
            }

            // ── Permission card (both modes) ──
            PermissionCard {
                Layout.fillWidth: true
                permission: backend.pendingPermission
            }

            // ── Attachment chips ──
            Flow {
                Layout.fillWidth: true
                visible: backend.hudAttachments.length > 0
                spacing: 6

                Repeater {
                    model: backend.hudAttachments
                    Rectangle {
                        required property int index
                        required property var modelData
                        radius: 6
                        color: backend.theme.surfaceAlt
                        border.color: backend.theme.border
                        border.width: 1
                        implicitWidth: hChipRow.implicitWidth + 12
                        implicitHeight: 22

                        RowLayout {
                            id: hChipRow
                            anchors.centerIn: parent
                            spacing: 5
                            Text {
                                text: (modelData.kind === "image" ? "🖼 " : modelData.kind === "audio" ? "🎙 " : "📎 ") + (modelData.name || "fichier")
                                color: backend.theme.text
                                font.pixelSize: 11
                            }
                            Text {
                                text: "×"
                                color: backend.theme.textMuted
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: backend.removeHudAttachment(index)
                                }
                            }
                        }
                    }
                }
            }

            // ── Compact queued messages strip (HUD) ──
            Rectangle {
                Layout.fillWidth: true
                visible: backend.queuedCount > 0
                radius: 8
                color: backend.theme.surfaceAlt
                border.color: backend.theme.accent
                border.width: 1
                implicitHeight: hudQueueCol.implicitHeight + 10

                ColumnLayout {
                    id: hudQueueCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 5
                    spacing: 4

                    Repeater {
                        model: backend.queuedMessages
                        RowLayout {
                            Layout.fillWidth: true
                            required property int index
                            required property var modelData
                            spacing: 6
                            Text {
                                Layout.fillWidth: true
                                text: backend.i18n["hud.queue_item"]
                                    .replace("{idx}", index + 1)
                                    .replace("{text}", modelData.text || ("(" + backend.i18n["common.attachment"] + ")"))
                                color: backend.theme.text
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            Button {
                                implicitHeight: 22
                                text: backend.i18n["common.push"]
                                onClicked: backend.pushQueuedNow(modelData.id)
                            }
                            ToolButton {
                                implicitWidth: 20
                                implicitHeight: 20
                                text: "×"
                                onClicked: backend.removeQueuedMessage(modelData.id)
                            }
                        }
                    }
                }
            }

            // ── Status / recording line ──
            RowLayout {
                Layout.fillWidth: true
                visible: (backend.isRecording && backend.recordingTarget === "hud") || backend.hudBusy || backend.busy
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: (backend.isRecording && backend.recordingTarget === "hud")
                          ? backend.i18n["hud.recording"].replace("{sec}", backend.recordingSeconds)
                          : (backend.hudStatus || backend.statusText)
                    color: (backend.isRecording && backend.recordingTarget === "hud") ? backend.theme.danger : backend.theme.textMuted
                    font.pixelSize: 11
                }
                Button {
                    visible: backend.busy || backend.hudBusy
                    text: backend.i18n["common.stop"]
                    onClicked: backend.cancelPrompt()
                }
            }

            // ── Input bar ──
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
                        font.pixelSize: 14
                        font.weight: Font.Bold
                    }
                    MouseArea {
                        anchors.fill: parent
                        onPressed: hud.startSystemMove()
                    }
                }

                TextField {
                    id: hudInput
                    Layout.fillWidth: true
                    placeholderText: backend.hudExpanded
                        ? backend.i18n["hud.placeholder_expanded"]
                        : backend.i18n["hud.placeholder"]
                    placeholderTextColor: backend.theme.textMuted
                    color: backend.theme.text
                    font.pixelSize: 14
                    background: null
                    onAccepted: hud.submit()
                    Keys.onPressed: (event) => {
                        if (event.matches(StandardKey.Paste) && backend.pasteImageFromClipboard("hud")) {
                            event.accepted = true
                        }
                    }
                }

                ToolButton {
                    implicitWidth: 32
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["composer.shot_region"]
                    onClicked: backend.captureScreenshot("region", "hud")
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "camera"; size: 16; color: backend.theme.text }
                    }
                }
                ToolButton {
                    implicitWidth: 32
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["common.clipboard"]
                    onClicked: backend.attachClipboard("hud")
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "clipboard"; size: 16; color: backend.theme.text }
                    }
                }
                ToolButton {
                    implicitWidth: 32
                    implicitHeight: 30
                    readonly property bool recActive: (backend.isRecording && backend.recordingTarget === "hud")
                        || (backend.dictationState === "recording" && backend.dictationMode === "in_app_hud")
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["composer.voice_tooltip"]
                    onClicked: {
                        if (backend.isRecording && backend.recordingTarget === "hud") {
                            backend.toggleVoiceRecording("hud")
                        } else {
                            backend.toggleDictation("in_app_hud")
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.RightButton
                        onClicked: backend.toggleVoiceRecording("hud")
                    }
                    contentItem: Item {
                        IconGlyph {
                            anchors.centerIn: parent
                            name: parent.parent.recActive ? "stop" : "mic"
                            size: 16
                            color: parent.parent.recActive ? backend.theme.danger : backend.theme.text
                        }
                    }
                }
                ToolButton {
                    visible: !backend.hudExpanded
                    implicitWidth: 30
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["header.web_open"]
                    onClicked: backend.openGeminiWeb()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "globe"; size: 15; color: backend.theme.text }
                    }
                }
                ToolButton {
                    visible: !backend.hudExpanded
                    implicitWidth: 30
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["common.new_conversation"]
                    onClicked: backend.openHudNewConversation()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "plus"; size: 16; color: backend.theme.text }
                    }
                }
                ToolButton {
                    visible: !backend.hudExpanded
                    implicitWidth: 30
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["hud.expand_tooltip"]
                    onClicked: backend.setHudExpanded(true)
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "maximize"; size: 15; color: backend.theme.text }
                    }
                }
                ToolButton {
                    visible: !backend.hudExpanded
                    implicitWidth: 30
                    implicitHeight: 30
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["header.float_tooltip"]
                    onClicked: backend.promoteHudToMain()
                    contentItem: Item {
                        IconGlyph { anchors.centerIn: parent; name: "float"; size: 15; color: backend.theme.accent }
                    }
                }
            }

            // ── Discreet inline Model / Reflection / Permission Mode row (Quickbar & Floating Chat) ──
            RowLayout {
                Layout.fillWidth: true
                spacing: 4

                CompactSelectPill {
                    iconName: "spark"
                    options: backend.modelOptions
                    currentValue: backend.currentModel
                    placeholder: backend.i18n["composer.model_placeholder"]
                    tooltipText: backend.i18n["composer.model_tooltip"]
                    maxLabelWidth: 130
                    onOptionSelected: (val) => backend.setModel(val)
                }

                CompactSelectPill {
                    iconName: "brain"
                    options: backend.effortOptions
                    currentValue: backend.currentEffort
                    placeholder: backend.i18n["composer.effort_placeholder"]
                    tooltipText: backend.i18n["composer.effort_tooltip"]
                    maxLabelWidth: 70
                    onOptionSelected: (val) => backend.setEffort(val)
                }

                CompactSelectPill {
                    iconName: "shield"
                    options: backend.modeOptions
                    currentValue: backend.currentMode
                    placeholder: backend.i18n["composer.mode_placeholder"]
                    tooltipText: backend.i18n["composer.mode_tooltip"]
                    accentHighlight: backend.currentMode !== "default"
                    maxLabelWidth: 92
                    onOptionSelected: (val) => backend.setMode(val)
                }

                Item { Layout.fillWidth: true }

                Text {
                    visible: !backend.hudExpanded
                    text: backend.currentCwdShort
                    color: backend.theme.textMuted
                    font.pixelSize: 10
                    elide: Text.ElideMiddle
                    Layout.maximumWidth: 140
                }
            }
        }

        // Bottom-right resize grip for expanded floating chat mode (Wayland native)
        Item {
            visible: backend.hudExpanded
            width: 18
            height: 18
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            Text {
                anchors.centerIn: parent
                text: "◢"
                font.pixelSize: 10
                color: backend.theme.textMuted
                opacity: 0.7
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.SizeFDiagCursor
                onPressed: hud.startSystemResize(Qt.BottomEdge | Qt.RightEdge)
            }
        }
    }
}
