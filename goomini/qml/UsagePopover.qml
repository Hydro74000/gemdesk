import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: root
    width: 340
    padding: 14
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    background: Rectangle {
        radius: 10
        color: backend.theme.card
        border.color: backend.theme.border
        border.width: 1
    }

    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: backend.i18n["usage.title"]
                color: backend.theme.text
                font.pixelSize: 14
                font.weight: Font.Bold
            }
            Text {
                visible: Boolean(backend.tierName)
                text: backend.tierName
                color: backend.theme.accent
                font.pixelSize: 11
                font.weight: Font.Medium
            }
            ToolButton {
                text: "↻"
                implicitWidth: 26
                implicitHeight: 26
                onClicked: backend.refreshUsage()
                contentItem: Text {
                    text: parent.text
                    color: backend.theme.text
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: Boolean(backend.usageData.error)
            text: backend.usageData.error || ""
            color: backend.theme.danger
            font.pixelSize: 11
            wrapMode: Text.Wrap
        }

        Repeater {
            model: backend.usageData.groups || []

            ColumnLayout {
                Layout.fillWidth: true
                required property var modelData
                spacing: 6

                Text {
                    text: modelData.name || ""
                    color: backend.theme.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }

                Repeater {
                    model: modelData.buckets || []

                    ColumnLayout {
                        Layout.fillWidth: true
                        required property var modelData
                        spacing: 3

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: modelData.window === "5h" ? backend.i18n["usage.window_5h"] : (modelData.window === "weekly" ? backend.i18n["usage.window_weekly"] : modelData.name)
                                color: backend.theme.textMuted
                                font.pixelSize: 11
                            }
                            Text {
                                text: (modelData.remaining_percent !== undefined ? modelData.remaining_percent : 0) + "%"
                                color: {
                                    var p = modelData.remaining_percent || 0
                                    if (p < 15) return backend.theme.danger
                                    if (p < 35) return backend.theme.warning
                                    return backend.theme.success
                                }
                                font.pixelSize: 11
                                font.weight: Font.Bold
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 6
                            radius: 3
                            color: backend.theme.surfaceAlt

                            Rectangle {
                                height: parent.height
                                radius: 3
                                width: parent.width * Math.max(0, Math.min(1, modelData.remaining_fraction || 0))
                                color: {
                                    var p = modelData.remaining_percent || 0
                                    if (p < 15) return backend.theme.danger
                                    if (p < 35) return backend.theme.warning
                                    return backend.theme.accent
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: Boolean(modelData.description)
                            text: modelData.description || ""
                            color: backend.theme.textMuted
                            font.pixelSize: 10
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
    }
}
