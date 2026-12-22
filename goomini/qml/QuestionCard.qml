import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property int messageRow: -1
    property var questions: []
    property bool submitted: false
    // Per-question state map: { idx: { selected: [...], otherEnabled: bool, otherText: "" } }
    property var answerState: ({})
    property int stateRev: 0

    onMessageRowChanged: {
        root.answerState = ({})
        root.stateRev++
    }

    radius: 10
    color: backend.theme.surfaceAlt
    border.color: root.submitted ? backend.theme.success : backend.theme.accent
    border.width: 1
    implicitHeight: cardCol.implicitHeight + 20

    function _ensureState(qIdx) {
        var st = root.answerState[qIdx]
        if (!st) {
            st = { selected: [], otherEnabled: false, otherText: "" }
            root.answerState[qIdx] = st
        }
        return st
    }

    function isRecommended(optText) {
        return /^\(recommended\)/i.test(optText || "")
    }

    function cleanOptionLabel(optText) {
        return (optText || "").replace(/^\(recommended\)\s*/i, "").trim()
    }

    function isOptionSelected(qIdx, optText) {
        var _ = root.stateRev
        var st = root.answerState[qIdx]
        return Boolean(st && st.selected.indexOf(optText) !== -1)
    }

    function isOtherEnabled(qIdx) {
        var _ = root.stateRev
        var st = root.answerState[qIdx]
        return Boolean(st && st.otherEnabled)
    }

    function getOtherText(qIdx) {
        var _ = root.stateRev
        var st = root.answerState[qIdx]
        return st ? (st.otherText || "") : ""
    }

    function toggleOption(qIdx, optText, isMulti) {
        if (root.submitted) return
        var st = _ensureState(qIdx)
        if (isMulti) {
            var pos = st.selected.indexOf(optText)
            if (pos === -1) st.selected.push(optText)
            else st.selected.splice(pos, 1)
        } else {
            st.selected = [optText]
            st.otherEnabled = false
        }
        root.stateRev++
    }

    function toggleOther(qIdx, isMulti) {
        if (root.submitted) return
        var st = _ensureState(qIdx)
        if (isMulti) {
            st.otherEnabled = !st.otherEnabled
        } else {
            st.selected = []
            st.otherEnabled = true
        }
        root.stateRev++
    }

    function setOtherText(qIdx, text) {
        if (root.submitted) return
        var st = _ensureState(qIdx)
        st.otherText = text
        if (text.trim().length > 0) {
            st.otherEnabled = true
        }
        root.stateRev++
    }

    readonly property int answeredCount: {
        var _ = root.stateRev
        var qs = root.questions || []
        var count = 0
        for (var i = 0; i < qs.length; i++) {
            var st = root.answerState[i]
            if (st && (st.selected.length > 0 || (st.otherEnabled && st.otherText.trim().length > 0))) {
                count++
            }
        }
        return count
    }

    function buildPayload() {
        var qs = root.questions || []
        var out = []
        for (var i = 0; i < qs.length; i++) {
            var st = root.answerState[i]
            if (!st) continue
            var sel = []
            for (var j = 0; j < st.selected.length; j++) {
                sel.push(root.cleanOptionLabel(st.selected[j]))
            }
            var other = st.otherEnabled ? (st.otherText || "").trim() : ""
            if (sel.length > 0 || other.length > 0) {
                out.push({
                    question: qs[i].question || ("Question " + (i + 1)),
                    selected: sel,
                    other: other
                })
            }
        }
        return out
    }

    function submit() {
        if (root.submitted) return
        var payload = buildPayload()
        if (payload.length === 0) return
        backend.submitQuestionAnswers(root.messageRow, payload)
    }

    ColumnLayout {
        id: cardCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 10
        spacing: 12

        // Header
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: root.submitted ? backend.theme.success : backend.theme.accent
            }

            Text {
                Layout.fillWidth: true
                text: root.submitted
                    ? backend.i18n["question.sent"]
                    : ((root.questions || []).length > 1
                        ? backend.i18n["question.title_multi"].replace("{count}", (root.questions || []).length)
                        : backend.i18n["question.title_single"])
                color: root.submitted ? backend.theme.success : backend.theme.accent
                font.pixelSize: 12
                font.weight: Font.Bold
            }

            Text {
                visible: !root.submitted
                text: backend.i18n["question.answered_count"]
                    .replace("{answered}", root.answeredCount)
                    .replace("{total}", (root.questions || []).length)
                color: backend.theme.textMuted
                font.pixelSize: 10
            }
        }

        // Questions list
        Repeater {
            model: root.questions || []
            ColumnLayout {
                id: qBlock
                Layout.fillWidth: true
                required property int index
                required property var modelData
                readonly property int qIdx: index
                readonly property bool isMulti: Boolean(modelData.isMultiSelect)
                spacing: 6

                Rectangle {
                    Layout.fillWidth: true
                    visible: qBlock.qIdx > 0
                    height: 1
                    color: backend.theme.border
                    opacity: 0.6
                }

                Text {
                    Layout.fillWidth: true
                    text: (qBlock.qIdx + 1) + ". " + (qBlock.modelData.question || "")
                        + (qBlock.isMulti ? backend.i18n["question.multi_hint"] : "")
                    color: backend.theme.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                }

                Repeater {
                    model: qBlock.modelData.options || []
                    Rectangle {
                        id: optRect
                        Layout.fillWidth: true
                        required property var modelData
                        readonly property bool selected: root.isOptionSelected(qBlock.qIdx, modelData)
                        readonly property bool recommended: root.isRecommended(modelData)

                        radius: 7
                        color: optRect.selected
                            ? backend.theme.accentSoft
                            : (optMouse.containsMouse && !root.submitted ? backend.theme.cardHover : backend.theme.surface)
                        border.color: optRect.selected
                            ? backend.theme.accent
                            : (optMouse.containsMouse && !root.submitted ? backend.theme.accent : backend.theme.border)
                        border.width: 1
                        implicitHeight: optRow.implicitHeight + 14

                        RowLayout {
                            id: optRow
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            spacing: 8

                            // Radio / Checkbox indicator
                            Rectangle {
                                width: 16
                                height: 16
                                radius: qBlock.isMulti ? 4 : 8
                                color: optRect.selected ? backend.theme.accent : "transparent"
                                border.color: optRect.selected ? backend.theme.accent : backend.theme.textMuted
                                border.width: 1.5
                                Layout.alignment: Qt.AlignTop
                                Layout.topMargin: 1

                                Text {
                                    anchors.centerIn: parent
                                    visible: optRect.selected
                                    text: qBlock.isMulti ? "✓" : "●"
                                    color: "#ffffff"
                                    font.pixelSize: qBlock.isMulti ? 10 : 7
                                    font.weight: Font.Bold
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                text: root.cleanOptionLabel(optRect.modelData)
                                color: backend.theme.text
                                font.pixelSize: 12
                                font.weight: optRect.selected ? Font.Medium : Font.Normal
                                wrapMode: Text.Wrap
                            }

                            Rectangle {
                                visible: optRect.recommended
                                radius: 4
                                color: Qt.rgba(Qt.color(backend.theme.success).r,
                                               Qt.color(backend.theme.success).g,
                                               Qt.color(backend.theme.success).b, 0.16)
                                border.color: Qt.rgba(Qt.color(backend.theme.success).r,
                                                      Qt.color(backend.theme.success).g,
                                                      Qt.color(backend.theme.success).b, 0.45)
                                border.width: 1
                                implicitWidth: recLbl.implicitWidth + 10
                                implicitHeight: 18
                                Text {
                                    id: recLbl
                                    anchors.centerIn: parent
                                    text: backend.i18n["question.recommended"]
                                    color: backend.theme.success
                                    font.pixelSize: 9
                                    font.weight: Font.DemiBold
                                }
                            }
                        }

                        MouseArea {
                            id: optMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: root.submitted ? Qt.ArrowCursor : Qt.PointingHandCursor
                            onClicked: root.toggleOption(qBlock.qIdx, optRect.modelData, qBlock.isMulti)
                        }
                    }
                }

                // Built-in "Autre" free-text option
                Rectangle {
                    id: otherRect
                    Layout.fillWidth: true
                    readonly property bool selected: root.isOtherEnabled(qBlock.qIdx)

                    radius: 7
                    color: otherRect.selected
                        ? backend.theme.accentSoft
                        : (otherMouse.containsMouse && !root.submitted ? backend.theme.cardHover : backend.theme.surface)
                    border.color: otherRect.selected
                        ? backend.theme.accent
                        : (otherMouse.containsMouse && !root.submitted ? backend.theme.accent : backend.theme.border)
                    border.width: 1
                    implicitHeight: otherCol.implicitHeight + 14

                    ColumnLayout {
                        id: otherCol
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 7
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                width: 16
                                height: 16
                                radius: qBlock.isMulti ? 4 : 8
                                color: otherRect.selected ? backend.theme.accent : "transparent"
                                border.color: otherRect.selected ? backend.theme.accent : backend.theme.textMuted
                                border.width: 1.5

                                Text {
                                    anchors.centerIn: parent
                                    visible: otherRect.selected
                                    text: qBlock.isMulti ? "✓" : "●"
                                    color: "#ffffff"
                                    font.pixelSize: qBlock.isMulti ? 10 : 7
                                    font.weight: Font.Bold
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                text: backend.i18n["question.other_label"]
                                color: backend.theme.text
                                font.pixelSize: 12
                                font.weight: otherRect.selected ? Font.Medium : Font.Normal
                            }
                        }

                        TextField {
                            id: otherField
                            Layout.fillWidth: true
                            visible: otherRect.selected
                            enabled: !root.submitted
                            placeholderText: backend.i18n["question.other_placeholder"]
                            placeholderTextColor: backend.theme.textMuted
                            color: backend.theme.text
                            font.pixelSize: 12
                            onTextEdited: root.setOtherText(qBlock.qIdx, text)
                            onAccepted: root.submit()
                            Connections {
                                target: root
                                function onMessageRowChanged() {
                                    otherField.text = ""
                                }
                            }
                            background: Rectangle {
                                radius: 6
                                color: backend.theme.card
                                border.color: otherField.activeFocus ? backend.theme.accent : backend.theme.border
                                border.width: 1
                            }
                        }
                    }

                    MouseArea {
                        id: otherMouse
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        height: 30
                        hoverEnabled: true
                        cursorShape: root.submitted ? Qt.ArrowCursor : Qt.PointingHandCursor
                        onClicked: {
                            root.toggleOther(qBlock.qIdx, qBlock.isMulti)
                            if (root.isOtherEnabled(qBlock.qIdx)) {
                                Qt.callLater(function() { otherField.forceActiveFocus() })
                            }
                        }
                    }
                }
            }
        }

        // Submit row
        RowLayout {
            Layout.fillWidth: true
            visible: !root.submitted
            spacing: 8

            Item { Layout.fillWidth: true }

            Button {
                text: backend.i18n["question.submit"]
                enabled: root.answeredCount > 0 && backend.connected
                leftPadding: 14
                rightPadding: 14
                topPadding: 6
                bottomPadding: 6
                onClicked: root.submit()
                background: Rectangle {
                    radius: 7
                    color: !parent.enabled ? backend.theme.surface
                         : (parent.hovered ? backend.theme.accentHover : backend.theme.accent)
                    border.color: parent.enabled ? "transparent" : backend.theme.border
                    border.width: 1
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
        }
    }
}
