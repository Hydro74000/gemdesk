import QtQuick
import QtQuick.Controls

TextEdit {
    id: root
    readOnly: true
    selectByMouse: true
    selectByKeyboard: true
    cursorVisible: false
    activeFocusOnPress: true
    persistentSelection: false
    wrapMode: TextEdit.Wrap
    color: backend.theme.text
    selectionColor: backend.theme.accent
    selectedTextColor: "#ffffff"

    HoverHandler {
        cursorShape: root.hoveredLink ? Qt.PointingHandCursor : Qt.IBeamCursor
    }

    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: (eventPoint) => {
            root.forceActiveFocus()
            ctxMenu.popup(root, eventPoint.position.x, eventPoint.position.y)
        }
    }

    Menu {
        id: ctxMenu
        popupType: Popup.Window

        MenuItem {
            text: backend.i18n["common.copy"]
            enabled: root.selectedText.length > 0
            onTriggered: {
                if (root.selectedText.length > 0) {
                    backend.copyText(root.selectedText)
                }
            }
        }
        MenuItem {
            text: backend.i18n["common.copy_all"]
            enabled: root.text.length > 0
            onTriggered: {
                root.selectAll()
                backend.copyText(root.selectedText)
                root.deselect()
            }
        }
        MenuSeparator {}
        MenuItem {
            text: backend.i18n["common.select_all"]
            enabled: root.text.length > 0
            onTriggered: root.selectAll()
        }
    }
}
