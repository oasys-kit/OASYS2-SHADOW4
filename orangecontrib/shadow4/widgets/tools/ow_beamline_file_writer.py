"""
Shadow4 Beamline File Writer: writes the beamline that arrives with the Shadow Data (source and elements, up to
this widget) into a json file. The file is loaded back with the menu Shadow4 > Load SHADOW4 beamline from JSON
file(s)... Optionally written as plain syned (no shadow4 classes or settings), for other syned programs.
The beams are not written (see the Shadow4 File Writer).
"""
import os

from AnyQt.QtWidgets import QMessageBox

from orangewidget import gui
from orangewidget.settings import Setting
from orangewidget.widget import Input, Output

from oasys2.widget import gui as oasysgui
from oasys2.widget.util import congruence
from oasys2.widget.widget import OWWidget, OWAction
from oasys2.canvas.util.canvas_util import add_widget_parameters_to_module

from syned.util.downgrade import downgrade

from orangecontrib.shadow4.util.shadow4_objects import ShadowData


class OWBeamlineFileWriter(OWWidget):
    name = "Shadow4 Beamline File Writer"
    description = "Utility: writes the shadow4 beamline (up to this widget) into a json file"
    icon = "icons/json_file_writer.png"
    maintainer = "Manuel Sanchez del Rio"
    maintainer_email = "srio(@at@)esrf.eu"
    priority = 7.5
    category = "Utility"
    keywords = ["data", "file", "write", "json", "beamline"]

    want_main_area = 0

    file_name = Setting("shadow4_beamline.json")
    plain_syned = Setting(0)
    is_automatic_run = Setting(1)

    class Inputs:
        shadow_data = Input("Shadow Data", ShadowData, default=True, auto_summary=False)

    class Outputs:
        shadow_data = Output("Shadow Data", ShadowData, default=True, auto_summary=False)

    input_data = None

    def __init__(self):
        super().__init__()

        self.runaction = OWAction("Write Beamline File", self)
        self.runaction.triggered.connect(self.write_file)
        self.addAction(self.runaction)

        self.setFixedWidth(590)
        self.setFixedHeight(260)

        box = oasysgui.widgetBox(self.controlArea, "Beamline File (json)", addSpace=True, orientation="vertical",
                                 width=570, height=160)

        gui.checkBox(box, self, "is_automatic_run", "Automatic Execution")
        gui.separator(box)

        file_box = oasysgui.widgetBox(box, "", addSpace=True, orientation="horizontal", width=550, height=35)
        self.le_file_name = oasysgui.lineEdit(file_box, self, "file_name", "File Name",
                                              labelWidth=120, valueType=str, orientation="horizontal")
        self.le_file_name.setFixedWidth(330)
        gui.button(file_box, self, "...", callback=self.selectFile)

        gui.comboBox(box, self, "plain_syned", label="Write as", labelWidth=120,
                     items=["shadow4 (reload with menu Shadow4)", "plain syned (downgrade)"],
                     sendSelectedValue=False, orientation="horizontal")

        gui.label(box, self, "The beamline written is the one built up to this widget (no beams).")

        button = gui.button(self.controlArea, self, "Write Beamline File", callback=self.write_file)
        button.setFixedHeight(45)

        gui.rubber(self.controlArea)

    def selectFile(self):
        file_name = oasysgui.selectSaveFileFromDialog(self, "Beamline json file", self.file_name,
                                                      file_extension_filter="JSON files (*.json)")
        if file_name: self.le_file_name.setText(file_name)  # None if cancelled

    @Inputs.shadow_data
    def set_input(self, shadow_data):
        if shadow_data is not None:
            self.input_data = shadow_data
            if self.is_automatic_run: self.write_file()

    def get_beamline_to_write(self):
        """(beamline, notes): the beamline as it will be written."""
        beamline, notes = self.input_data.beamline, []
        if self.plain_syned:
            beamline, report = downgrade(beamline)
            notes += report
        return beamline, notes

    def write_file(self):
        self.setStatusMessage("")
        try:
            if self.input_data is None or self.input_data.beamline is None:
                raise Exception("Shadow Data (with beamline) not present")
            congruence.checkDir(self.file_name)
            beamline, notes = self.get_beamline_to_write()
            beamline.to_json(self.file_name)
            self.setStatusMessage("File Out: " + os.path.split(self.file_name)[1])
            if notes and not self.is_automatic_run:
                QMessageBox.information(self, "Beamline written", "\n".join(notes), QMessageBox.Ok)
            self.Outputs.shadow_data.send(self.input_data)
        except Exception as exception:
            QMessageBox.critical(self, "Error", str(exception), QMessageBox.Ok)


add_widget_parameters_to_module(__name__)
