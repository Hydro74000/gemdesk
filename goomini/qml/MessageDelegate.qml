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
    required property var planSteps
    required property var questions
    required property bool questionsAnswered
    required property var attachments
    required property string timestamp
    required property bool streaming

    readonly property bool isUser: role === "user"
    readonly property bool compactSteps: backend.settingsMap.compact_tool_steps !== false
    // Auto-expand human-readable update_steps checklists by default; keep raw tool-call lists collapsed.
    property int userStepsOverride: -1  // -1: auto, 0: collapsed, 1: expanded
    readonly property bool stepsExpanded: userStepsOverride === -1 ? stepsSummary.hasPlan : (userStepsOverride === 1)
    property bool rawToolsExpanded: false
    readonly property string latestThoughtLine: {
        var t = (root.thought || "").replace(/\r\n/g, "\n").trim()
        if (!t) return ""
        var lines = t.split("\n")
        for (var i = lines.length - 1; i >= 0; i--) {
            var ln = lines[i].trim()
            if (ln.length > 0) {
                ln = ln.replace(/^[#>*\-\s]+/, "").replace(/\*\*/g, "").replace(/`/g, "").trim()
                if (ln.length > 0) return ln
            }
        }
        return ""
    }

    readonly property var stepsSummary: {
        var plans = root.planSteps || []
        var tools = root.toolCalls || []
        if (plans.length > 0) {
            var pTotal = plans.length
            var pDone = 0
            var pErrs = 0
            var pActive = null
            for (var p = 0; p < pTotal; p++) {
                var pst = plans[p].status || ""
                if (pst === "done" || pst === "skipped") pDone++
                else if (pst === "failed") pErrs++
                else if (pst === "in_progress") pActive = plans[p]
            }
            var pRatio = pTotal > 0 ? (pDone + pErrs) / pTotal : 0
            var pLabel = ""
            if (pActive) {
                pLabel = (pDone + 1) + "/" + pTotal + " · " + pActive.title
            } else if (pDone + pErrs >= pTotal) {
                pLabel = (pErrs > 0
                    ? backend.i18n["message.steps_done_errors"].replace("{errs}", pErrs)
                    : backend.i18n["message.steps_done"]).replace(/\{total\}/g, pTotal)
            } else {
                pLabel = backend.i18n["message.steps_count"].replace("{done}", pDone).replace("{total}", pTotal)
                    + (plans[pTotal - 1] ? (" · " + plans[pTotal - 1].title) : "")
            }
            return {
                hasPlan: true,
                total: pTotal,
                toolCount: tools.length,
                done: pDone,
                errs: pErrs,
                running: Boolean(pActive) || (root.streaming && (pDone + pErrs) < pTotal),
                ratio: pRatio,
                label: pLabel
            }
        }

        var total = tools.length
        var done = 0
        var errs = 0
        var inProg = null
        var last = total > 0 ? tools[total - 1] : null
        for (var i = 0; i < total; i++) {
            var st = tools[i].status || ""
            if (st === "completed") done++
            else if (st === "failed" || st === "error") errs++
            else if (st === "in_progress") inProg = tools[i]
        }
        var active = inProg || last
        var ratio = total > 0 ? (done + errs) / total : 0
        var label = ""
        if (inProg || root.streaming) {
            label = backend.i18n["message.progress_label"].replace("{current}", done + errs).replace("{total}", total)
                + (active && active.title ? (" · " + active.title) : "")
        } else if (total > 0) {
            label = (total > 1 ? backend.i18n["message.step_plural"] : backend.i18n["message.step_single"]).replace("{total}", total)
            if (errs > 0) {
                label += (errs > 1 ? backend.i18n["message.error_plural"] : backend.i18n["message.error_single"]).replace("{errs}", errs)
            }
            if (active && active.title) label += " · " + active.title
        }
        return {
            hasPlan: false,
            total: total,
            toolCount: total,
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
                    text: root.isUser ? backend.i18n["common.you"] : backend.i18n["common.gemini"]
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
                    text: backend.i18n["message.streaming"]
                    color: backend.theme.accent
                    font.pixelSize: 10
                }

                Item { Layout.fillWidth: true }

                ToolButton {
                    visible: Boolean(root.rawText)
                    implicitWidth: 24
                    implicitHeight: 22
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["message.promote_tooltip"]
                    onClicked: backend.openPromoteMemory(root.index)
                    contentItem: Item {
                        IconGlyph {
                            anchors.centerIn: parent
                            name: "brain"
                            size: 13
                            color: parent.parent.hovered ? backend.theme.accent : backend.theme.textMuted
                        }
                    }
                    background: Rectangle {
                        radius: 4
                        color: parent.hovered ? backend.theme.cardHover : "transparent"
                    }
                }

                ToolButton {
                    visible: Boolean(root.rawText)
                    implicitWidth: 24
                    implicitHeight: 22
                    text: "⧉"
                    ToolTip.visible: hovered
                    ToolTip.text: backend.i18n["message.copy_markdown_tooltip"]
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

            // Collapsible thinking block with live 1-line reflection ticker even when collapsed
            Rectangle {
                Layout.fillWidth: true
                visible: !root.isUser && Boolean(root.thought)
                radius: 8
                color: backend.theme.surfaceAlt
                border.color: (root.streaming && !root.htmlText) ? backend.theme.accent : backend.theme.border
                border.width: 1
                implicitHeight: thoughtCol.implicitHeight + 12

                ColumnLayout {
                    id: thoughtCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 6
                    spacing: 6

                    RowLayout {
                        id: thoughtHeader
                        Layout.fillWidth: true
                        spacing: 6

                        Rectangle {
                            visible: root.streaming && !root.htmlText
                            Layout.alignment: Qt.AlignTop
                            Layout.topMargin: 4
                            width: 6
                            height: 6
                            radius: 3
                            color: backend.theme.accent
                        }

                        Text {
                            Layout.alignment: Qt.AlignTop
                            text: (root.thoughtExpanded ? "▾ " : "▸ ") + backend.i18n["message.reasoning"]
                            color: (root.streaming && !root.htmlText) ? backend.theme.accent : backend.theme.textMuted
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }

                        Text {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignTop
                            visible: !root.thoughtExpanded && Boolean(root.latestThoughtLine)
                            text: "· " + root.latestThoughtLine
                            color: (root.streaming && !root.htmlText) ? backend.theme.text : backend.theme.textMuted
                            font.pixelSize: 11
                            font.italic: true
                            wrapMode: Text.Wrap
                        }

                        Item {
                            Layout.fillWidth: true
                            visible: root.thoughtExpanded || !Boolean(root.latestThoughtLine)
                        }

                        Text {
                            Layout.alignment: Qt.AlignTop
                            text: root.thoughtExpanded ? backend.i18n["common.hide"] : backend.i18n["common.show"]
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                        }
                    }

                    SelectableText {
                        Layout.fillWidth: true
                        visible: root.thoughtExpanded
                        text: root.thought.trim()
                        color: backend.theme.textMuted
                        font.pixelSize: 11
                        wrapMode: TextEdit.Wrap
                    }
                }

                MouseArea {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: Math.max(28, thoughtHeader.implicitHeight + 12)
                    cursorShape: Qt.PointingHandCursor
                    onClicked: backend.toggleThought(root.index)
                }
            }

            // Compact progress bar + caption (update_steps checklist if present, else tool summary)
            Rectangle {
                Layout.fillWidth: true
                visible: !root.isUser && root.stepsSummary.total > 0 && (root.compactSteps || root.stepsSummary.hasPlan)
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
                            text: root.stepsExpanded ? (backend.i18n["common.hide"] + " ▾") : (backend.i18n["common.details"] + " ▸")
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

                    // User-friendly plan checklist when expanded (if update_steps was used)
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: root.stepsExpanded && root.stepsSummary.hasPlan
                        spacing: 3

                        Repeater {
                            model: root.planSteps || []
                            RowLayout {
                                Layout.fillWidth: true
                                required property var modelData
                                spacing: 6
                                Text {
                                    text: modelData.status === "done" ? "✓"
                                        : modelData.status === "in_progress" ? "●"
                                        : modelData.status === "failed" ? "✕"
                                        : "○"
                                    color: modelData.status === "done" ? backend.theme.success
                                         : modelData.status === "in_progress" ? backend.theme.accent
                                         : modelData.status === "failed" ? backend.theme.danger
                                         : backend.theme.textMuted
                                    font.pixelSize: 11
                                    font.weight: Font.Bold
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.title || ""
                                    color: modelData.status === "done" ? backend.theme.textMuted : backend.theme.text
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Text {
                            visible: root.stepsSummary.toolCount > 0 && root.compactSteps
                            text: (root.rawToolsExpanded
                                ? backend.i18n["message.raw_tools_hide"]
                                : backend.i18n["message.raw_tools_show"]).replace("{count}", root.stepsSummary.toolCount)
                            color: backend.theme.accent
                            font.pixelSize: 10
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.rawToolsExpanded = !root.rawToolsExpanded
                            }
                        }
                    }
                }

                MouseArea {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: 36
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.userStepsOverride = root.stepsExpanded ? 0 : 1
                }
            }

            // Detailed tool calls (lazily instantiated only in Detailed mode or when expanded)
            Loader {
                Layout.fillWidth: true
                active: !root.isUser && root.stepsSummary.toolCount > 0 && (
                    !root.compactSteps
                    || (root.stepsExpanded && (!root.stepsSummary.hasPlan || root.rawToolsExpanded))
                )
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

            // Interactive question card (ask_question)
            QuestionCard {
                Layout.fillWidth: true
                visible: !root.isUser && root.questions && root.questions.length > 0
                messageRow: root.index
                questions: root.questions || []
                submitted: root.questionsAnswered
            }

            // Message body (selectable Markdown HTML for assistant, plain selectable text for user)
            SelectableText {
                Layout.fillWidth: true
                visible: root.isUser && Boolean(root.rawText)
                textFormat: TextEdit.PlainText
                text: root.rawText
                color: backend.theme.text
                font.pixelSize: backend.settingsMap.font_size || 13
                wrapMode: TextEdit.Wrap
            }

            SelectableText {
                Layout.fillWidth: true
                visible: !root.isUser && Boolean(root.htmlText)
                textFormat: TextEdit.RichText
                text: root.htmlText
                color: backend.theme.text
                font.pixelSize: backend.settingsMap.font_size || 13
                wrapMode: TextEdit.Wrap
                onLinkActivated: (url) => Qt.openUrlExternally(url)
            }

            Text {
                Layout.fillWidth: true
                visible: !root.isUser && root.streaming && !root.htmlText && !root.thought && (!root.toolCalls || root.toolCalls.length === 0)
                text: backend.i18n["message.thinking_status"]
                color: backend.theme.textMuted
                font.italic: true
                font.pixelSize: 12
            }
        }
    }
}
