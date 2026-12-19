import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property string iconName: ""
    property string currentValue: ""
    property var options: []
    property string placeholder: "—"
    property string tooltipText: ""
    property bool accentHighlight: false
    property int maxLabelWidth: 138
    signal optionSelected(string value)

    readonly property string currentLabel: {
        var opts = root.options || []
        for (var i = 0; i < opts.length; i++) {
            if (opts[i].value === root.currentValue) {
                return opts[i].name || opts[i].value
            }
        }
        return root.currentValue || root.placeholder
    }

    implicitWidth: Math.min(maxLabelWidth + 40, pillRow.implicitWidth + 14)
    implicitHeight: 24
    radius: 6
    color: (pillMouse.containsMouse || popMenu.visible)
        ? backend.theme.cardHover
        : (root.accentHighlight ? backend.theme.accentSoft : "transparent")
    border.color: (pillMouse.containsMouse || popMenu.visible)
        ? backend.theme.border
        : (root.accentHighlight ? Qt.rgba(Qt.color(backend.theme.accent).r,
                                          Qt.color(backend.theme.accent).g,
                                          Qt.color(backend.theme.accent).b, 0.4) : "transparent")
    border.width: 1

    RowLayout {
        id: pillRow
        anchors.centerIn: parent
        spacing: 4

        IconGlyph {
            visible: Boolean(root.iconName)
            name: root.iconName
            size: 12
            color: root.accentHighlight
                ? backend.theme.accent
                : (pillMouse.containsMouse || popMenu.visible ? backend.theme.text : backend.theme.textMuted)
        }

        Text {
            text: root.currentLabel
            color: root.accentHighlight
                ? backend.theme.accent
                : (pillMouse.containsMouse || popMenu.visible ? backend.theme.text : backend.theme.textMuted)
            font.pixelSize: 11
            font.weight: root.accentHighlight ? Font.Medium : Font.Normal
            elide: Text.ElideRight
            Layout.maximumWidth: root.maxLabelWidth
        }

        Text {
            text: "▾"
            color: backend.theme.textMuted
            font.pixelSize: 9
        }
    }

    ToolTip.visible: pillMouse.containsMouse && !popMenu.visible && Boolean(root.tooltipText)
    ToolTip.delay: 500
    ToolTip.text: root.tooltipText

    MouseArea {
        id: pillMouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            if (popMenu.visible) {
                popMenu.close()
            } else {
                popMenu.popup(root, 0, -popMenu.implicitHeight - 4)
            }
        }
    }

    Menu {
        id: popMenu
        popupType: Popup.Window
        padding: 4

        background: Rectangle {
            implicitWidth: 210
            radius: 8
            color: backend.theme.card
            border.color: backend.theme.border
            border.width: 1
        }

        Instantiator {
            model: root.options || []
            delegate: MenuItem {
                required property var modelData
                readonly property bool isCurrent: modelData.value === root.currentValue
                text: modelData.name || modelData.value
                implicitHeight: modelData.description ? 42 : 30

                background: Rectangle {
                    radius: 5
                    color: parent.highlighted ? backend.theme.cardHover
                         : (parent.isCurrent ? backend.theme.accentSoft : "transparent")
                }

                contentItem: RowLayout {
                    spacing: 6
                    Text {
                        text: parent.parent.isCurrent ? "✓" : " "
                        color: backend.theme.accent
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        Layout.preferredWidth: 12
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text {
                            Layout.fillWidth: true
                            text: modelData.name || modelData.value
                            color: parent.parent.parent.isCurrent ? backend.theme.accent : backend.theme.text
                            font.pixelSize: 12
                            font.weight: parent.parent.parent.isCurrent ? Font.DemiBold : Font.Normal
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: Boolean(modelData.description)
                            text: modelData.description || ""
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                    }
                }

                onTriggered: root.optionSelected(modelData.value)
            }
            onObjectAdded: (index, object) => popMenu.insertItem(index, object)
            onObjectRemoved: (index, object) => popMenu.removeItem(object)
        }
    }
}
