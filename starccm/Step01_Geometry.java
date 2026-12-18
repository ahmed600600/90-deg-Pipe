// Simcenter STAR-CCM+ Java Macro: Step 01 - Geometry Import & Region Setup
// Matches OpenFOAM 14 3D 90-deg Pipe Bend (D = 0.05 m, R/D = 1.5, 5D inlet, 10D outlet)
// Usage: starccm+ -batch Step01_Geometry.java -new
package macro;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Locale;

import star.common.*;
import star.base.neo.*;
import star.meshing.*;
import star.cadmodeler.*;

public class Step01_Geometry extends StarMacro {

    private static final String DEFAULT_WORK_DIR = "C:\\Users\\Admin\\Desktop\\90-pipe-star";

    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        long t0 = System.nanoTime();

        File workDir = resolveWorkDir(sim);
        File stlFile = resolveCadFile(workDir, "pipeBend.stl");
        if (stlFile == null) {
            throw new RuntimeException("Missing pipeBend.stl in " + workDir.getAbsolutePath()
                + "\\cad\\ or parent cad\\ (regenerate via: freecad -c scripts/build_cad_freecad.py)");
        }

        // Import watertight multi-region STL (coordinates in meters: inlet, outlet, walls)
        Units meters = (Units) sim.getUnitsManager().getObject("m");
        PartImportManager importMgr = sim.get(PartImportManager.class);
        importMgr.importStlPart(stlFile.getAbsolutePath(), "OneSurfacePerPatch", meters, true, 1.0E-5);

        /*
         * Alternative STEP CAD import (if you prefer NURBS STEP over watertight STL):
         * File stepFile = new File(cadDir, "pipeBend.step");
         * importMgr.importCadPart(stepFile.getAbsolutePath(), "SharpEdges", 30.0, 2, true, 1.0E-5, false, false);
         * Note: pipeBend.step is exported in mm; set Units or scale factor 0.001 and split faces into inlet/outlet/walls.
         */

        // Locate imported pipeBend composite/geometry part
        MeshPartFactory partFactory = sim.get(MeshPartFactory.class);
        GeometryPart pipePart = locatePipePart(sim);
        pipePart.setPresentationName("pipeBend");

        // Create local refinement box around the 90-deg bend (matches OpenFOAM bendBox)
        // Bounds: min = (0.22, -0.035, -0.035) m, max = (0.36, 0.140, 0.035) m
        SimpleBlockPart bendBox = partFactory.createNewBlockPart(sim.get(SimulationPartManager.class));
        bendBox.setPresentationName("bendBox");
        bendBox.setCoordinateSystem(sim.getCoordinateSystemManager().getLabCoordinateSystem());
        bendBox.getCorner1().setCoordinate(meters, meters, meters, new DoubleVector(new double[]{0.22, -0.035, -0.035}));
        bendBox.getCorner2().setCoordinate(meters, meters, meters, new DoubleVector(new double[]{0.36, 0.140, 0.035}));
        bendBox.rebuildSimpleShapePart();

        // Create Fluid Region and assign boundaries matching OpenFOAM patches: inlet, outlet, walls
        Region fluidRegion = sim.getRegionManager().createEmptyRegion();
        fluidRegion.setPresentationName("Fluid");
        fluidRegion.getPartGroup().addObjects(pipePart);

        for (PartSurface ps : pipePart.getPartSurfaces()) {
            String sName = ps.getPresentationName().toLowerCase(Locale.ROOT);
            Boundary b = fluidRegion.getBoundaryManager().createEmptyBoundary();
            if (sName.contains("inlet")) {
                b.setPresentationName("inlet");
                b.setBoundaryType(InletBoundary.class);
            } else if (sName.contains("outlet")) {
                b.setPresentationName("outlet");
                b.setBoundaryType(PressureBoundary.class);
            } else {
                b.setPresentationName("walls");
                b.setBoundaryType(WallBoundary.class);
            }
            b.getPartSurfaceGroup().addObjects(ps);
        }

        double elapsedSec = (System.nanoTime() - t0) / 1.0e9;
        appendTiming(new File(workDir, "starccm_timings.csv"), "step01_geometry_sec", elapsedSec, -1);

        File outSim = new File(workDir, "pipeBend_01_geom.sim");
        sim.saveState(outSim.getAbsolutePath());
        sim.println(String.format(Locale.US, "Step01_Geometry complete in %.3f s -> %s", elapsedSec, outSim.getAbsolutePath()));
    }

    private GeometryPart locatePipePart(Simulation sim) {
        Collection<GeometryPart> parts = sim.get(SimulationPartManager.class).getParts();
        for (GeometryPart p : parts) {
            if (!p.getPresentationName().equals("bendBox")) {
                return p;
            }
        }
        throw new RuntimeException("No imported pipeBend GeometryPart found.");
    }

    private File resolveCadFile(File workDir, String filename) {
        File[] candidates = new File[]{
            new File(new File(workDir, "cad"), filename),
            new File(workDir, filename),
            new File(new File(workDir.getParentFile(), "cad"), filename)
        };
        for (File c : candidates) {
            if (c.exists()) return c;
        }
        return null;
    }

    private File resolveWorkDir(Simulation sim) {
        File winDir = new File(DEFAULT_WORK_DIR);
        if (winDir.exists()) return winDir;
        String sdir = sim.getSessionDir();
        if (sdir != null && !sdir.isEmpty()) {
            File f = new File(sdir);
            if (f.exists()) return f;
        }
        return new File(".").getAbsoluteFile();
    }

    private void appendTiming(File csvFile, String stage, double wallSec, long cells) {
        boolean writeHeader = !csvFile.exists();
        try (PrintWriter pw = new PrintWriter(new FileWriter(csvFile, true))) {
            if (writeHeader) {
                pw.println("stage,wall_sec,cell_count");
            }
            pw.printf(Locale.US, "%s,%.3f,%d%n", stage, wallSec, cells);
        } catch (Exception e) {
            getActiveSimulation().println("Warning: could not write timing CSV: " + e.getMessage());
        }
    }
}
