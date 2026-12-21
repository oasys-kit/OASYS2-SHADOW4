__author__ = 'L. Rebuffi'

import webbrowser
from oasys2.canvas.menus.menu import OMenu

# json loading: loader of syned-gui-2 (the module, not the class: OASYS creates every menu class found here)
from syned_gui.json_loading import load_menu
from syned_gui.json_loading.json_to_canvas import discover_widget_mappings

from orangecontrib.shadow4.widgets.gui.ow_automatic_element import AutomaticElement
from orangecontrib.shadow4.widgets.gui.ow_generic_element import GenericElement

try:
    from orangecontrib.shadow4.widgets.tools.ow_plot_xy import PlotXY
    from orangecontrib.shadow4.widgets.tools.ow_histogram import Histogram

    from orangecontrib.shadow4.widgets.preprocessors.ow_bragg import OWBragg
    from orangecontrib.shadow4.widgets.preprocessors.ow_prerefl import OWPrerefl
    from orangecontrib.shadow4.widgets.preprocessors.vls_pgm_coefficients_calculator import OWVlsPgmCoefficientsCalculator
except:
    pass

def is_shadow4(obj):
    return type(obj).__module__.split(".")[0] == "shadow4"


def needs_upgrade(obj):
    """True if some part of the beamline (or object) is plain syned."""
    from syned.beamline.beamline import Beamline
    if not isinstance(obj, Beamline): return not is_shadow4(obj)
    source = obj.get_light_source()
    if source is not None and not is_shadow4(source) and type(source).__name__ != "EmptyLightSource": return True
    return any(not is_shadow4(element.get_optical_element()) for element in obj.get_beamline_elements())


class Shadow4Menu(load_menu.JsonLoadActions, OMenu):
    KIND  = "SHADOW4"
    TITLE = "Load SHADOW4 beamline"

    def __init__(self):
        super().__init__(name="Shadow4")

        self.openContainer()
        self.addContainer("Plotting")
        self.addSubMenu("Select Detailed Plots on all Source and O.E. widgets")
        self.addSubMenu("Select Preview Plots on all Source and O.E. widgets")
        self.addSubMenu("Select No Plots on all Source and O.E. widgets")
        self.addSeparator()
        self.addSubMenu("Enable all the Plotting widgets")
        self.addSubMenu("Disable all the Plotting widgets")
        self.addSeparator()
        self.addSubMenu("Clear all the cumulated plots")
        self.closeContainer()
        self.addSubMenu("Execute all the Preprocessor widgets")
        self.addSeparator()
        self.addSubMenu("Shadow4 Documentation")
        self.addSeparator()
        for entry in self.json_menu_entries(self.KIND): self.addSubMenu(entry)  # executeAction_9, executeAction_10

    def __set_plot_visibility(self, vt, pg):
        try:
            for node in self.canvas_main_window.current_document().scheme().nodes:
                widget = self.canvas_main_window.current_document().scheme().widget_for_node(node)

                if isinstance(widget, GenericElement):
                    if hasattr(widget, "view_type") and hasattr(widget, "_set_plot_quality"):
                        widget.view_type = vt
                        widget._set_plot_quality()

                    if hasattr(widget, "plot_undulator_graph") and hasattr(widget, "refresh_specific_undulator_plots"):
                        widget.plot_undulator_graph = pg
                        widget.refresh_specific_undulator_plots()
                    elif hasattr(widget, "plot_bm_graph") and hasattr(widget, "refresh_specific_bm_plots"):
                        widget.plot_bm_graph = pg
                        widget.refresh_specific_bm_plots()
                    elif hasattr(widget, "plot_wiggler_graph") and hasattr(widget, "refresh_specific_wiggler_plots"):
                        widget.plot_wiggler_graph = pg
                        widget.refresh_specific_wiggler_plots()

        except Exception as exception:
            super(Shadow4Menu, self).showCriticalMessage(message=exception.args[0])

    def executeAction_1(self, action): self.__set_plot_visibility(0, 1)

    def executeAction_2(self, action): self.__set_plot_visibility(1, 1)

    def executeAction_3(self, action): self.__set_plot_visibility(2, 0)

    def __set_preprocessor_enabled(self, enabled):
        try:
            for link in self.canvas_main_window.current_document().scheme().links:
                if link.enabled != enabled:
                    widget = self.canvas_main_window.current_document().scheme().widget_for_node(link.sink_node)
                    if isinstance(widget, (PlotXY, Histogram)): link.set_enabled(enabled)
        except Exception as exception:
            super(Shadow4Menu, self).showCriticalMessage(message=exception.args[0])

    #ENABLE PLOTS
    def executeAction_4(self, action): self.__set_preprocessor_enabled(True)

    def executeAction_5(self, action): self.__set_preprocessor_enabled(False)

    def executeAction_6(self, action):
        try:
            for node in self.canvas_main_window.current_document().scheme().nodes:
                widget = self.canvas_main_window.current_document().scheme().widget_for_node(node)

                if isinstance(widget, AutomaticElement) and hasattr(widget, "clear_results"):
                    widget.clear_results(interactive=False)
        except Exception as exception:
            super(Shadow4Menu, self).showCriticalMessage(message=exception.args[0])

    def executeAction_7(self, action):
        try:
            for node in self.canvas_main_window.current_document().scheme().nodes:
                widget = self.canvas_main_window.current_document().scheme().widget_for_node(node)
                if isinstance(widget, (OWBragg, OWVlsPgmCoefficientsCalculator, OWPrerefl)): widget.compute()
        except Exception as exception:
            super(Shadow4Menu, self).showCriticalMessage(message=exception.args[0])

    def executeAction_8(self, action):
        try:
            webbrowser.open("https://shadow4.readthedocs.io/")
        except Exception as exception:
            super(Shadow4Menu, self).showCriticalMessage(message=exception.args[0])

    #########################################################
    # json loading (loader of syned-gui-2; widgets: config_from_json of this add-on)
    #########################################################
    def executeAction_9(self, action): self.load_json_files()

    def executeAction_10(self, action): self.load_json_url()

    def discover_mappings(self):
        import orangecontrib.shadow4 as shadow4_addon
        return discover_widget_mappings(shadow4_addon.config_from_json)

    def convert(self, obj):
        """A plain syned file (e.g. written by another program) is first upgraded to shadow4."""
        if not needs_upgrade(obj): return obj, []
        import shadow4  # noqa: loads the shadow4 classes named in the files
        from shadow4.tools.json_upgrade import upgrade
        new, report = upgrade(obj)
        return new, ["upgraded to shadow4: %s" % line for line in report]
