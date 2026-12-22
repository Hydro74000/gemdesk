import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property var tc: ({})
    property bool expanded: false

    radius: 8
    color: backend.theme.surfaceAlt
    border.color: statusColor(tc.status)
    border.width: 1
    implicitHeight: innerCol.implicitHeight + 14

    function statusColor(status) {
        if (status === "completed") return backend.theme.success
        if (status === "failed" || status === "error") return backend.theme.danger
        if (status === "in_progress") return backend.theme.accent
        return backend.theme.border
    }

    function kindGlyph(kind) {
        if (kind === "read") return "📄"
        if (kind === "edit") return "✏️"
        if (kind === "delete") return "🗑"
        if (kind === "search") return "🔎"
        if (kind === "execute") return "⚡"
        if (kind === "fetch") return "🌐"
        return "🔧"
    }

    function statusLabel(status) {
        if (status === "completed") return backend.i18n["common.ok"]
        if (status === "failed" || status === "error") return backend.i18n["common.error"]
        if (status === "in_progress") return backend.i18n["common.in_progress"]
        return backend.i18n["common.pending"]
    }

    ColumnLayout {
        id: innerCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 7
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: root.kindGlyph(root.tc.kind || "")
                font.pixelSize: 12
            }

            Text {
                Layout.fillWidth: true
                text: root.tc.title || backend.i18n["common.tool"]
                color: backend.theme.text
                font.pixelSize: 12
                font.weight: Font.Medium
                maximumLineCount: 1
                elide: Text.ElideRight
            }

            Rectangle {
                radius: 4
                color: Qt.rgba(Qt.color(root.statusColor(root.tc.status)).r,
                               Qt.color(root.statusColor(root.tc.status)).g,
                               Qt.color(root.statusColor(root.tc.status)).b, 0.18)
                implicitWidth: stLabel.implicitWidth + 10
                implicitHeight: 18

                Text {
                    id: stLabel
                    anchors.centerIn: parent
                    text: root.statusLabel(root.tc.status || "")
                    color: root.statusColor(root.tc.status)
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                }
            }

            Text {
                visible: Boolean((root.tc.detail || "") || (root.tc.diff || ""))
                text: root.expanded ? "▾" : "▸"
                color: backend.theme.textMuted
                font.pixelSize: 12
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: root.expanded && Boolean((root.tc.detail || "") || (root.tc.diff || ""))
            spacing: 6

            Rectangle {
                Layout.fillWidth: true
                visible: Boolean(root.tc.diff || "")
                radius: 6
                color: backend.theme.codeBg
                border.color: backend.theme.border
                border.width: 1
                implicitHeight: diffText.implicitHeight + 12

                SelectableText {
                    id: diffText
                    anchors.fill: parent
                    anchors.margins: 6
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.WrapAnywhere
                    text: root.tc.diff || ""
                    color: backend.theme.text
                    font.family: "monospace"
                    font.pixelSize: 11
                }
            }

            Rectangle {
                Layout.fillWidth: true
                visible: Boolean(root.tc.detail || "")
                radius: 6
                color: backend.theme.codeBg
                border.color: backend.theme.border
                border.width: 1
                implicitHeight: Math.min(220, detailText.implicitHeight + 12)
                clip: true

                Flickable {
                    anchors.fill: parent
                    anchors.margins: 6
                    contentWidth: width
                    contentHeight: detailText.implicitHeight
                    clip: true

                    SelectableText {
                        id: detailText
                        width: parent.width
                        textFormat: TextEdit.PlainText
                        wrapMode: TextEdit.WrapAnywhere
                        text: root.tc.detail || ""
                        color: backend.theme.textMuted
                        font.family: "monospace"
                        font.pixelSize: 11
                    }
                }
            }
        }
    }

    MouseArea {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 32
        cursorShape: Boolean((root.tc.detail || "") || (root.tc.diff || "")) ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: {
            if ((root.tc.detail || "") || (root.tc.diff || "")) {
                root.expanded = !root.expanded
            }
        }
    }
}
