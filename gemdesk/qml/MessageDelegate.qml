import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property int index
    required property string role
    required property string rawText
    required property string htmlText
    required property string thought
    required property bool thoughtExpanded
    required property var toolCalls
    required property var attachments
    required property string timestamp
    required property bool streaming

    readonly property bool isUser: role === "user"
    readonly property bool compactSteps: backend.settingsMap.compact_tool_steps !== false
    property bool stepsExpanded: false

    readonly property var stepsSummary: {
        var list = root.toolCalls || []
        var total = list.length
        var done = 0
        var errs = 0
        var inProg = null
        var last = total > 0 ? list[total - 1] : null
        for (var i = 0; i < total; i++) {
            var st = list[i].status || ""
            if (st === "completed") done++
            else if (st === "failed" || st === "error") errs++
            else if (st === "in_progress") inProg = list[i]
        }
        var active = inProg || last
        var ratio = total > 0 ? (done + errs) / total : 0
        var label = ""
        if (inProg || root.streaming) {
            label = "Progression " + (done + errs) + "/" + total + (active && active.title ? (" · " + active.title) : "")
        } else if (total > 0) {
            label = total + (total > 1 ? " étapes" : " étape")
            if (errs > 0) label += " (" + errs + (errs > 1 ? " erreurs)" : " erreur)")
            if (active && active.title) label += " · " + active.title
        }
        return {
            total: total,
            done: done,
            errs: errs,
            running: Boolean(inProg) || (root.streaming && total > 0 && (done + errs) < total),
            ratio: ratio,
            label: label
        }
    }

    width: ListView.view ? ListView.view.width : 600
    implicitHeight: bubble.implicitHeight + 10

    Rectangle {
        id: bubble
        anchors.right: root.isUser ? parent.right : undefined
        anchors.left: root.isUser ? undefined : parent.left
        width: root.isUser ? Math.min(root.width * 0.78, Math.max(120, contentCol.implicitWidth + 28)) : root.width
        radius: root.isUser ? 12 : 10
        color: root.isUser ? backend.theme.userBubble : backend.theme.card
        border.color: root.isUser ? Qt.rgba(Qt.color(backend.theme.accent).r,
                                            Qt.color(backend.theme.accent).g,
                                            Qt.color(backend.theme.accent).b, 0.35) : backend.theme.border
        border.width: 1
        implicitHeight: contentCol.implicitHeight + 22

        ColumnLayout {
            id: contentCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 11
            spacing: 8

            // Header row
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    text: root.isUser ? "Vous" : "Gemini"
                    color: root.isUser ? backend.theme.accent : backend.theme.text
                    font.pixelSize: 11
                    font.weight: Font.Bold
                }

                Text {
                    visible: Boolean(root.timestamp)
                    text: root.timestamp
                    color: backend.theme.textMuted
                    font.pixelSize: 10
                }

                Text {
                    visible: root.streaming
                    text: "● en cours…"
                    color: backend.theme.accent
                    font.pixelSize: 10
                }

                Item { Layout.fillWidth: true }

                ToolButton {
                    visible: Boolean(root.rawText)
                    implicitWidth: 24
                    implicitHeight: 22
                    text: "⧉"
                    ToolTip.visible: hovered
                    ToolTip.text: "Copier le Markdown"
                    onClicked: backend.copyMessage(root.index)
                    contentItem: Text {
                        text: parent.text
                        color: backend.theme.textMuted
                        font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 4
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }
            }

            // Attachments chips (user messages)
            Flow {
                Layout.fillWidth: true
                visible: root.attachments && root.attachments.length > 0
                spacing: 6

                Repeater {
                    model: root.attachments || []
                    Rectangle {
                        required property var modelData
                        radius: 6
                        color: backend.theme.surfaceAlt
                        border.color: backend.theme.border
                        border.width: 1
                        implicitWidth: attLbl.implicitWidth + 14
                        implicitHeight: 22

                        Text {
                            id: attLbl
                            anchors.centerIn: parent
                            text: (modelData.kind === "image" ? "🖼 " : modelData.kind === "audio" ? "🎙 " : "📎 ") + (modelData.name || "fichier")
                            color: backend.theme.text
                            font.pixelSize: 11
                        }
                    }
                }
            }

            // Collapsible thinking block
            Rectangle {
                Layout.fillWidth: true
                visible: !root.isUser && Boolean(root.thought)
                radius: 8
                color: backend.theme.surfaceAlt
                border.color: backend.theme.border
                border.width: 1
                implicitHeight: thoughtCol.implicitHeight + 12

                ColumnLayout {
                    id: thoughtCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 6
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text {
                            text: (root.thoughtExpanded ? "▾ " : "▸ ") + "Raisonnement"
                            color: backend.theme.textMuted
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                        Item { Layout.fillWidth: true }
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: root.thoughtExpanded
                        text: root.thought
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                }

                MouseArea {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: 24
                    cursorShape: Qt.PointingHandCursor
                    onClicked: backend.toggleThought(root.index)
                }
            }

            // Compact progress bar + caption (default) with on-demand expand
            Rectangle {
                Layout.fillWidth: true
                visible: !root.isUser && root.stepsSummary.total > 0 && root.compactSteps
                radius: 8
                color: backend.theme.surfaceAlt
                border.color: root.stepsSummary.errs > 0 ? backend.theme.danger
                            : (root.stepsSummary.running ? backend.theme.accent : backend.theme.border)
                border.width: 1
                implicitHeight: progCol.implicitHeight + 12

                ColumnLayout {
                    id: progCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 6
                    spacing: 5

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 7

                        Rectangle {
                            width: 7
                            height: 7
                            radius: 4
                            color: root.stepsSummary.errs > 0 ? backend.theme.danger
                                 : (root.stepsSummary.running ? backend.theme.accent : backend.theme.success)
                        }

                        Text {
                            Layout.fillWidth: true
                            text: root.stepsSummary.label
                            color: backend.theme.text
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            maximumLineCount: 1
                            elide: Text.ElideRight
                        }

                        Text {
                            text: root.stepsExpanded ? "Masquer ▾" : "Détails ▸"
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 4
                        radius: 2
                        color: backend.theme.codeBg

                        Rectangle {
                            height: parent.height
                            radius: 2
                            width: parent.width * Math.max(0.06, Math.min(1, root.stepsSummary.ratio))
                            color: root.stepsSummary.errs > 0 ? backend.theme.danger
                                 : (root.stepsSummary.running ? backend.theme.accent : backend.theme.success)
                        }
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.stepsExpanded = !root.stepsExpanded
                }
            }

            // Detailed tool calls (lazily instantiated only in Detailed mode or when expanded)
            Loader {
                Layout.fillWidth: true
                active: !root.isUser && root.stepsSummary.total > 0 && (!root.compactSteps || root.stepsExpanded)
                visible: active
                sourceComponent: ColumnLayout {
                    spacing: 6
                    Repeater {
                        model: root.toolCalls || []
                        ToolCallCard {
                            Layout.fillWidth: true
                            required property var modelData
                            tc: modelData
                        }
                    }
                }
            }

            // Message body (Markdown HTML for assistant, plain selectable text for user)
            Text {
                Layout.fillWidth: true
                visible: root.isUser && Boolean(root.rawText)
                text: root.rawText
                color: backend.theme.text
                font.pixelSize: backend.settingsMap.font_size || 13
                wrapMode: Text.Wrap
            }

            Text {
                Layout.fillWidth: true
                visible: !root.isUser && Boolean(root.htmlText)
                textFormat: Text.RichText
                text: root.htmlText
                color: backend.theme.text
                font.pixelSize: backend.settingsMap.font_size || 13
                wrapMode: Text.Wrap
                linkColor: backend.theme.accent
                onLinkActivated: (url) => Qt.openUrlExternally(url)
            }

            Text {
                Layout.fillWidth: true
                visible: !root.isUser && root.streaming && !root.htmlText && (!root.toolCalls || root.toolCalls.length === 0)
                text: "Réflexion…"
                color: backend.theme.textMuted
                font.italic: true
                font.pixelSize: 12
            }
        }
    }
}
