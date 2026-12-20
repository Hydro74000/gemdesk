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
            text: "Copier"
            enabled: root.selectedText.length > 0
            onTriggered: {
                if (root.selectedText.length > 0) {
                    backend.copyText(root.selectedText)
                }
            }
        }
        MenuItem {
            text: "Copier tout"
            enabled: root.text.length > 0
            onTriggered: {
                root.selectAll()
                backend.copyText(root.selectedText)
                root.deselect()
            }
        }
        MenuSeparator {}
        MenuItem {
            text: "Tout sélectionner"
            enabled: root.text.length > 0
            onTriggered: root.selectAll()
        }
    }
}
