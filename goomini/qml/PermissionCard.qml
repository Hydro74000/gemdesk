import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property var permission: ({})

    visible: Boolean(permission && permission.reqId !== undefined)
    radius: 10
    color: backend.theme.card
    border.color: backend.theme.warning
    border.width: 1.5
    implicitHeight: col.implicitHeight + 24

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 12
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: backend.theme.warning
            }

            Text {
                Layout.fillWidth: true
                text: root.permission.title || backend.i18n["permission.title_fallback"]
                color: backend.theme.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }

            Rectangle {
                visible: backend.pendingPermissionCount > 1
                radius: 8
                color: backend.theme.warning
                implicitWidth: qText.implicitWidth + 10
                implicitHeight: 18

                Text {
                    id: qText
                    anchors.centerIn: parent
                    text: "1 / " + backend.pendingPermissionCount
                    color: "#ffffff"
                    font.pixelSize: 10
                    font.weight: Font.Bold
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: Boolean(root.permission.description)
            text: root.permission.description || ""
            color: backend.theme.textMuted
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        Flow {
            Layout.fillWidth: true
            spacing: 8

            Repeater {
                model: root.permission.options || []

                Button {
                    required property var modelData
                    text: modelData.name || modelData.optionId
                    font.pixelSize: 12
                    padding: 6
                    leftPadding: 12
                    rightPadding: 12

                    background: Rectangle {
                        radius: 6
                        color: {
                            var k = modelData.kind || ""
                            if (k.indexOf("reject") >= 0 || k.indexOf("deny") >= 0) {
                                return parent.hovered ? backend.theme.danger : backend.theme.surfaceAlt
                            }
                            if (k.indexOf("allow_always") >= 0) {
                                return parent.hovered ? backend.theme.success : backend.theme.accentSoft
                            }
                            return parent.hovered ? backend.theme.accentHover : backend.theme.accent
                        }
                        border.color: backend.theme.border
                        border.width: 1
                    }

                    contentItem: Text {
                        text: parent.text
                        color: {
                            var k = modelData.kind || ""
                            if (k.indexOf("allow_once") >= 0 || k === "allow") return "#ffffff"
                            return backend.theme.text
                        }
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    onClicked: backend.respondPermission(modelData.optionId)
                }
            }

            Button {
                text: backend.i18n["common.cancel"]
                font.pixelSize: 12
                background: Rectangle {
                    radius: 6
                    color: parent.hovered ? backend.theme.cardHover : "transparent"
                    border.color: backend.theme.border
                    border.width: 1
                }
                contentItem: Text {
                    text: parent.text
                    color: backend.theme.textMuted
                    font.pixelSize: 12
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                onClicked: backend.respondPermission("")
            }
        }
    }
}
